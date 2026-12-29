use super::*;

#[test]
fn three_consecutive_failures_then_exponential_to_fifteen_minutes() {
    let mut held = Held::default();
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
