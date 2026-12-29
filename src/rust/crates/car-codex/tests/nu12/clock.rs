use super::*;

#[test]
fn three_consecutive_failures_then_exponential_to_fifteen_minutes() {
    let mut held = Retry::default();
    for wait in [0., 0., 60., 120., 240., 480., 900., 900.] {
        let now = held.retry;
        held.failed(now);
        assert_eq!(held.retry - now, wait);
    }
}

#[test]
fn expire_even_when_no_caller_comes_back() {
    let held = Held {
        last: 100.,
        ..Held::default()
    };
    assert!(!held.idle(159.99));
    assert!(held.idle(160.));
    assert!(held.idle(90.));
}
#[test]
fn hold_ends_at_the_deadline_and_oldest_failure_is_evicted() {
    let mut held = Held::default();
    for _ in 0..3 {
        held.failed("a", 10.);
    }
    assert!(held.conversations["a"].retry > 69.);
    assert!(held.conversations["a"].retry <= 70.);
    for i in 1..=64 {
        held.failed(&i.to_string(), 10. + i as f64);
    }
    assert_eq!(held.conversations.len(), 64);
    assert!(!held.conversations.contains_key("a"));
}
