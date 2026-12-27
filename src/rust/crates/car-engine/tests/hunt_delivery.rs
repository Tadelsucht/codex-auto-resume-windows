mod r6_world;
use car_engine::py::{get, text_of};
use car_machine::json::Value;
use r6_world::{NOW, World, record};

fn chain(state: &str) -> World {
    let mut parent = record();
    parent.insert("state".into(), state.into());
    parent.insert("home_key".into(), "".into());
    parent.insert("interruption_id".into(), "parent".into());
    if state != "submission_unknown" {
        parent.insert("recovery_turn_id".into(), "child".into());
    }
    World {
        parent: Some(parent),
        listed: true,
        progress: Some(true),
        ..World::default()
    }
}

fn called(w: &World, name: &str) -> bool {
    w.calls.borrow().iter().any(|s| s == name)
}

#[test]
fn a_failed_marker_lookup_cannot_start_a_new_chain() {
    let mut w = chain("submission_unknown");
    w.markers_error = true;
    w.parent
        .as_mut()
        .unwrap()
        .insert("cancel_requested".into(), Value::Bool(true));
    let result = w.engine().collect();
    assert!(called(&w, "turn_markers"));
    assert!(!called(&w, "register"), "orphaned child");
    assert!(result.is_err());
    w.markers_error = false;
    // Found now, and still not this look: the next watch ties the turn to its record first (the test below).
    w.engine().collect().unwrap();
    assert!(!called(&w, "register"));
    let parent = w.parent.as_mut().unwrap();
    parent.insert("state".into(), "cancelled".into());
    w.engine().collect().unwrap();
    assert!(called(&w, "register"));
}

#[test]
fn a_child_waits_until_the_failed_turn_was_observed_for_handover() {
    for state in [
        "turn_started",
        "submitting",
        "queued",
        "submission_unknown",
        "withdrawn_unconfirmed",
    ] {
        a_child_waits(state);
    }
}

/// A turn the watch said it cannot tie to its record is waited for no longer: the failure is recovered as its own.
#[test]
fn a_child_of_a_receipt_that_cannot_be_told_is_registered() {
    for why in ["ambiguous_receipt", "duplicate_marker"] {
        let mut w = chain("submission_unknown");
        let parent = w.parent.as_mut().unwrap();
        parent.insert("last_error".into(), why.into());
        w.engine().collect().unwrap();
        assert!(called(&w, "register"), "{why}");
    }
}

/// The watch lets go of an unknown send after a day: nobody will tie a turn that turns up then, and its failure is
/// recovered. One it still follows, or whose item may be in the queue, is waited for.
#[test]
fn a_child_of_a_send_the_watch_let_go_of_is_registered() {
    for (hours, queue, registered) in [
        (25.0, Value::Null, true),
        (23.0, Value::Null, false),
        (25.0, Value::from("an item"), false),
    ] {
        let mut w = chain("submission_unknown");
        let parent = w.parent.as_mut().unwrap();
        parent.insert("queue_id".into(), queue);
        parent.insert("detected_at".into(), Value::Float(NOW - 100_000.0));
        parent.insert("submitted_at".into(), Value::Float(NOW - hours * 3600.0));
        parent.insert("last_error".into(), "no_receipt_do_not_resend".into());
        w.engine().collect().unwrap();
        assert_eq!(called(&w, "register"), registered, "{hours} hours");
    }
}

fn a_child_waits(state: &str) {
    let mut w = chain(state);
    w.engine().collect().unwrap();
    assert!(!called(&w, "register"), "{state}");
    let parent = w.parent.as_mut().unwrap();
    parent.insert("user_joined".into(), Value::Bool(true));
    parent.insert("state".into(), "handed_over".into());
    w.engine().collect().unwrap();
    assert!(called(&w, "register"));
}

#[test]
fn unreadable_progress_does_not_spend_a_childs_budget() {
    let mut w = chain("turn_completed");
    w.progress = None;
    w.engine().collect().unwrap();
    assert!(!called(&w, "register"));
    w.progress = Some(true);
    w.engine().collect().unwrap();
    assert!(called(&w, "register"));
}

#[test]
fn lag_at_the_first_look_is_durable_before_settle() {
    let w = World::default();
    let mut row = record();
    row.insert("state".into(), "withdrawn_unconfirmed".into());
    row.insert("withdraw_reason".into(), "paused".into());
    row.insert("withdraw_deleted".into(), Value::Bool(true));
    row.insert("withdrawn_at".into(), Value::Float(NOW - 1.0));
    w.current.replace(Some(row));
    w.lagging.set(true);
    let mut engine = w.engine();
    engine.observe_projections().unwrap();
    w.lagging.set(false);
    engine.watch().unwrap();
    assert_eq!(
        text_of(w.current.borrow().as_ref().unwrap(), "withdraw_reason"),
        Some("projection_stale")
    );
}

#[test]
fn missing_history_is_not_a_later_turn() {
    let mut w = World {
        missing: true,
        ..World::default()
    };
    w.current.replace(Some(record()));
    w.lagging.set(true);
    w.engine().tick().unwrap();
    assert!(!called(&w, "send"));
    assert_ne!(
        get(w.current.borrow().as_ref().unwrap(), "state"),
        &Value::from("superseded")
    );
    // It waits for its next look with the lag's own reason, and is not due before (this world's clock stands still).
    let next = get(w.current.borrow().as_ref().unwrap(), "next_retry_at").clone();
    assert_eq!(next, Value::Float(NOW + 60.0));
    let due = Value::Float(NOW - 1.0);
    let waits = w
        .current
        .borrow_mut()
        .as_mut()
        .unwrap()
        .insert("next_retry_at".into(), due);
    assert!(waits.is_some());
    w.missing = false;
    w.lagging.set(false);
    w.engine().tick().unwrap();
    assert!(called(&w, "send"));
}

#[test]
fn a_failed_last_marker_read_gives_the_claim_back() {
    let w = World {
        marker_error: true,
        ..World::default()
    };
    w.current.replace(Some(record()));
    w.engine().tick().unwrap();
    assert!(called(&w, "marker_presence"));
    assert!(!called(&w, "send"));
    assert!(called(&w, "release_claim"));
}

#[test]
fn already_removed_words_cannot_be_spent_again() {
    let w = World::default();
    w.current.replace(Some(record()));
    w.once.replace(Some("Only for the first attempt".into()));
    w.engine().tick().unwrap();
    assert!(called(&w, "unchanged"));
    let sent = w.sent.borrow();
    let words = sent.as_ref().unwrap().as_str().unwrap();
    assert!(!words.contains("Only for the first attempt"));
    assert!(!called(&w, "log.once_words_sent"));
    assert!(!called(&w, "restore"));
}

#[test]
fn a_failed_claim_reread_releases_only_the_claim_we_just_made() {
    let w = World::default();
    w.current.replace(Some(record()));
    w.fail_claim_read.set(true);
    w.engine().tick().unwrap();
    assert!(!w.fail_claim_read.get());
    assert!(!called(&w, "send"));
    assert!(called(&w, "release_claim"));
    // A fresh engine observing an existing claim cannot know that the launch never started.
    w.calls.borrow_mut().clear();
    w.engine().watch().unwrap();
    assert!(!called(&w, "release_claim"));
    assert!(!called(&w, "send"));
}
