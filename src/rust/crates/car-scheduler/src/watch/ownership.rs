//! An edit can leave both the marker and the queue id intact (A17). The claim's digest of its words is there to see that,
//! and for nothing else: an item is a person's only where the digest is known and the item's words are known to be others.
//! A claim with none (v0.6.28 queued it) and an item that cannot be compared are ours by marker and queue id, as they were.
use super::*;

fn original(row: &Row) -> Option<String> {
    let gates = text_of(row, "gate_eval")?;
    let fields = car_machine::json::from_str(gates)
        .ok()?
        .into_object()
        .ok()?;
    text_of(&fields, "words_hash").map(str::to_owned)
}

fn others(item: &Map, sent: &str) -> bool {
    text_of(item, "words_hash").is_some_and(|now| now != sent)
}

/// Asked again at the delete, including duplicate receipts and items that returned after a withdrawal: a person can have
/// written over the words since the look that decided it.
pub(super) fn unchanged<H: Host>(host: &H, row: &Row, thread: &str, id: &str) -> bool {
    let Some(sent) = original(row) else {
        return true;
    };
    let proof = host.proof(row);
    host.watch_source()
        .queued_rows(thread, &proof)
        .map_or(true, |items| {
            items
                .iter()
                .any(|item| text_of(item, "id") == Some(id) && !others(item, &sent))
        })
}

pub(super) fn edited<H: Host>(host: &mut H, row: &Row, items: &[Map]) -> Py<bool> {
    let Some(sent) = original(row) else {
        return Ok(false);
    };
    if items.is_empty() || !items.iter().all(|item| others(item, &sent)) {
        return Ok(false);
    }
    host.transition(
        row,
        "handed_over",
        Some("queued_item_edited"),
        None,
        None,
        Row::new(),
    )?;
    Ok(true)
}
