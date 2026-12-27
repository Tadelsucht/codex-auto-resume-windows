//! What an incoming Standard watcher cannot follow.
use super::*;
use std::time::{Duration, Instant};

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(30)
}

#[test]
fn leaving_the_edition_takes_back_its_queue_without_a_send_or_a_pause() {
    let (mut w, plug) = message("leave");
    restarted(&mut w, &plug);
    assert!(w.engine.finish_records(deadline()));
    assert_eq!(queued(&w), 0);
    assert_eq!(plug.0.lock().unwrap().told, ["sent", "withdrawn"]);
    assert_eq!(w.sim.sends.load(Ordering::SeqCst), 1);
    assert!(car_machine::pyval::truthy(
        &w.store.settings().unwrap()["enabled"]
    ));
}

#[test]
fn losing_the_queue_refuses_the_change_until_the_outgoing_edition_can_finish() {
    let (mut w, plug) = message("leave-busy");
    restarted(&mut w, &plug);
    assert!(!w.engine.finish_records(Instant::now()));
    assert_eq!(queued(&w), 1);
    let lock = queue_db(&w);
    lock.execute_batch("BEGIN EXCLUSIVE").unwrap();
    assert!(!w.engine.finish_records(deadline()));
    lock.execute_batch("ROLLBACK").unwrap();
    assert_eq!(queued(&w), 1);
    assert_eq!(plug.0.lock().unwrap().told, ["sent"]);
    assert!(w.engine.finish_records(deadline()));
    assert_eq!(queued(&w), 0);
}

#[test]
fn an_edit_survives_the_outgoing_watchers_restart() {
    let (mut w, plug) = message("leave-edit");
    edit_queued(&w, "Go on with the list", "Only the first of the list");
    restarted(&mut w, &plug);
    assert!(w.engine.finish_records(deadline()));
    assert_eq!(queued(&w), 1);
    assert_eq!(plug.0.lock().unwrap().told, ["sent", "handed_over"]);
}

#[test]
fn a_missing_comparison_never_authorizes_automatic_deletion() {
    let (mut w, plug) = message("leave-unknown");
    let proof = w.store.state_dir.join("usage-answers.sqlite");
    if proof.exists() {
        std::fs::rename(&proof, proof.with_extension("missing")).unwrap();
    }
    restarted(&mut w, &plug);
    assert!(w.engine.finish_records(deadline()));
    assert_eq!(queued(&w), 1);
    assert_eq!(plug.0.lock().unwrap().told, ["sent", "handed_over"]);
}
