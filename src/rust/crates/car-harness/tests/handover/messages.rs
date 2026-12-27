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
