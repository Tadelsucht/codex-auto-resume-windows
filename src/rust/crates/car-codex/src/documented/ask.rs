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
        "state" => {
            let params = object(vec![
                ("threadId", Value::from(id)),
                ("includeTurns", Value::Bool(false)),
            ]);
            let reply = (pages.call)(READ_METHODS[0], params)?;
            let result = checked(&reply, id, None)?;
            tables::state(&tx, id, checked(reduce::get(result, "thread")?, id, None)?)?;
        }
        "queue" => {
            let mut seen = HashSet::new();
            pages.list(READ_METHODS[3], None, |row| {
                let key = reduce::uuid(row, "id")?;
                if !seen.insert(key.to_owned()) {
                    return Err(Error::unavailable());
                }
                tables::queued(&tx, id, key, row)
            })?;
        }
        "history" => {
            let mut turns = Vec::new();
            let mut seen = HashSet::new();
            pages.list(READ_METHODS[1], None, |row| {
                let turn = reduce::turn(row)?;
                if !seen.insert(turn.id.clone()) {
                    return Err(Error::unavailable());
                }
                turns.push(turn);
                Ok(())
            })?;
            turns.reverse();
            let after = scope.after.as_ref();
            let anchor = match after {
                Some(at) => {
                    turns
                        .iter()
                        .position(|turn| turn.id == at.turn_id)
                        .ok_or_else(Error::unavailable)? as i64
                        + 1
                }
                None => 0,
            };
            let mut items = HashSet::new();
            for (index, turn) in turns.into_iter().enumerate() {
                let number = tables::ordinal(after, index as i64 + 1, anchor)?;
                let mut first = None;
                pages.list(READ_METHODS[2], Some(&turn.id), |row| {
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
                    Ok(())
                })?;
                tables::turn(&tx, id, &turn, number, first)?;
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
        mut visit: impl FnMut(&Map) -> Result<()>,
    ) -> Result<()> {
        let mut seen = HashSet::new();
        let mut cursor = None;
        while self.remaining > 0 {
            self.remaining -= 1;
            let mut params = vec![
                ("threadId", Value::from(self.thread)),
                ("limit", Value::from(LIMIT as i64)),
            ];
            if let Some(next) = cursor.take() {
                params.push(("cursor", next));
            }
            if let Some(id) = turn {
                params.push(("turnId", Value::from(id)));
                params.push(("sortDirection", Value::lit("asc")));
            } else if method == READ_METHODS[1] {
                params.push(("sortDirection", Value::lit("desc")));
                params.push(("itemsView", Value::lit("notLoaded")));
            }
            let result = (self.call)(method, object(params))?;
            let page = checked(&result, self.thread, turn)?;
            let Value::Array(rows) = reduce::get(page, "data")? else {
                return Err(Error::unavailable());
            };
            if rows.len() > LIMIT {
                return Err(Error::unavailable());
            }
            for row in rows {
                visit(checked(row, self.thread, turn)?)?;
            }
            let next = reduce::get(page, "nextCursor")?;
            if let Some(more) = page.get("hasMore")
                && more != &Value::Bool(!matches!(next, Value::Null))
            {
                return Err(Error::unavailable());
            }
            match next {
                Value::Null => return Ok(()),
                Value::Str(text)
                    if (1..=2048).contains(&text.len())
                        && text.as_str().is_some()
                        && seen.insert(text.clone()) =>
                {
                    cursor = Some(Value::Str(text.clone()));
                }
                _ => return Err(Error::unavailable()),
            }
        }
        Err(Error::unavailable())
    }
}
