//! A single scope and one budget across all the lists, including the separate items of every turn.
use super::{Connection, Kind, Scope, reduce, tables};
use crate::{Error, Result, appserver::READ_METHODS, system::object};
use car_machine::{
    domain::ids,
    json::{Map, Value},
    pyval,
};
use std::collections::HashSet;

// Enough for 300 turns and their items even at two turns per page (450 calls).
// Charge empty pages too. A cursor is opaque and short-lived, local to its list.
const PAGES: usize = 512;
const LIMIT: usize = 16;
type Call<'a> = dyn FnMut(&str, Value) -> Result<Value> + 'a;

pub(super) fn thread(scope: &Scope) -> Result<&str> {
    // A Scope cannot distinguish a split chain from unrelated ids. Ask
    // independent candidates separately until the caller can prove that distinction.
    let [id] = scope.threads.as_slice() else {
        return Err(Error::unavailable());
    };
    if !ids::is_uuid(&Value::from(id.as_str())) {
        return Err(Error::unavailable());
    }
    Ok(id)
}

pub(super) fn read(
    kind: &'static Kind,
    scope: &Scope,
    mut call: impl FnMut(&str, Value) -> Result<Value>,
) -> Result<Connection> {
    let id = thread(scope)?;
    let mut db = tables::new(kind)?;
    let tx = db.transaction()?;
    let mut pages = Pages {
        call: &mut call,
        remaining: PAGES,
        thread: id,
    };
    match kind.name {
        "queue" => {
            let mut seen = HashSet::new();
            pages.list(READ_METHODS[2], None, LIMIT, |row| {
                let key = reduce::uuid(row, "id")?;
                if !seen.insert(key.to_owned()) {
                    return Err(Error::unavailable());
                }
                tables::queued(&tx, id, key, row)?;
                Ok(false)
            })?;
        }
        "history" => {
            let after = scope.after.as_ref();
            if after.is_some() && scope.newest.is_some() {
                return Err(Error::unavailable());
            }
            let mut turns = Vec::new();
            let mut seen = HashSet::new();
            let count = scope.newest.map(|n| n as usize);
            if count != Some(0) {
                pages.list(
                    READ_METHODS[0],
                    None,
                    count.unwrap_or(LIMIT).min(LIMIT),
                    |row| {
                        let turn = reduce::turn(row)?;
                        if !seen.insert(turn.id.clone()) {
                            return Err(Error::unavailable());
                        }
                        let anchor = after.is_some_and(|a| a.turn_id == turn.id);
                        turns.push(turn);
                        Ok(anchor || count == Some(turns.len()))
                    },
                )?;
            }
            if after.is_some_and(|a| turns.last().is_none_or(|t| t.id != a.turn_id)) {
                return Err(Error::unavailable());
            }
            let mut items = HashSet::new();
            for (index, turn) in turns.iter().rev().enumerate() {
                let number = tables::ordinal(after, index as i64 + 1, 1)?;
                let mut first = None;
                pages.list(READ_METHODS[1], Some(&turn.id), 8, |row| {
                    let item = match row.get("item") {
                        Some(inner) if !row.contains_key("type") && row.contains_key("turnId") => {
                            checked(inner, id, Some(&turn.id))?
                        }
                        Some(_) => return Err(Error::unavailable()),
                        None => row,
                    };
                    let key = reduce::item_id(item)?;
                    if !items.insert(key.to_owned()) {
                        return Err(Error::unavailable());
                    }
                    if tables::item(&tx, id, &turn.id, key, item)? && first.is_none() {
                        first = Some(key.to_owned());
                    }
                    Ok(false)
                })?;
                tables::turn(&tx, id, turn, number, first)?;
            }
            // An offset cursor can repeat a row (checked above), a stable cursor
            // can skip a new head entirely. Fence the item reads too. With turns
            // appended at the head, either insertion changes this witness.
            if let Some(head) = turns.first() {
                let mut same = false;
                pages.list(READ_METHODS[0], None, 1, |row| {
                    same = reduce::turn(row)? == *head;
                    Ok(true)
                })?;
                if !same {
                    return Err(Error::unavailable());
                }
            }
        }
        _ => return Err(Error::unavailable()),
    }
    tx.commit()?;
    db.execute_batch("PRAGMA query_only=ON")?;
    Ok(db)
}

fn checked<'a>(value: &'a Value, thread: &str, turn: Option<&str>) -> Result<&'a Map> {
    let row = reduce::map(value)?;
    if let Some(nested) = row.get("thread")
        && reduce::text(reduce::map(nested)?, "id")? != thread
    {
        return Err(Error::unavailable());
    }
    if row.contains_key(crate::appserver::OVERSIZE)
        || row.get("threadId").is_some_and(|v| !pyval::is(v, thread))
        || row
            .get("turnId")
            .is_some_and(|v| turn.is_none_or(|id| !pyval::is(v, id)))
    {
        return Err(Error::unavailable());
    }
    Ok(row)
}

struct Pages<'a> {
    call: &'a mut Call<'a>,
    remaining: usize,
    thread: &'a str,
}

impl Pages<'_> {
    fn list(
        &mut self,
        method: &str,
        turn: Option<&str>,
        limit: usize,
        mut visit: impl FnMut(&Map) -> Result<bool>,
    ) -> Result<()> {
        let mut seen = HashSet::new();
        let mut cursor = None;
        while self.remaining > 0 {
            self.remaining -= 1;
            let mut params = vec![
                ("threadId", Value::from(self.thread)),
                ("limit", Value::from(limit as i64)),
            ];
            if let Some(next) = cursor.take() {
                params.push(("cursor", next));
            }
            if let Some(id) = turn {
                params.push(("turnId", Value::from(id)));
                params.push(("sortDirection", Value::lit("asc")));
            } else if method == READ_METHODS[0] {
                params.push(("sortDirection", Value::lit("desc")));
                params.push(("itemsView", Value::lit("notLoaded")));
            }
            let result = (self.call)(method, object(params))?;
            let page = checked(&result, self.thread, turn)?;
            let Value::Array(rows) = reduce::get(page, "data")? else {
                return Err(Error::unavailable());
            };
            if rows.len() > limit {
                return Err(Error::unavailable());
            }
            let next = reduce::get(page, "nextCursor")?;
            if let Some(more) = page.get("hasMore")
                && more != &Value::Bool(!matches!(next, Value::Null))
            {
                return Err(Error::unavailable());
            }
            match next {
                Value::Null => {}
                Value::Str(text)
                    if (1..=2048).contains(&text.len())
                        && text.as_str().is_some()
                        && seen.insert(text.clone()) =>
                {
                    cursor = Some(Value::Str(text.clone()));
                }
                _ => return Err(Error::unavailable()),
            }
            for row in rows {
                if visit(checked(row, self.thread, turn)?)? {
                    return Ok(());
                }
            }
            if cursor.is_none() {
                return Ok(());
            }
        }
        Err(Error::unavailable())
    }
}
