use car_codex::usage::parse_usage;
use car_machine::json::{Value, from_str};

fn unknown(raw: &str) {
    let reply = from_str(raw).unwrap();
    let usage = parse_usage(&reply).unwrap();
    assert_eq!(usage.get("available"), Some(&Value::Null), "{raw}");
}

#[test]
fn an_unreadable_modern_map_cannot_authorize_the_legacy_window() {
    unknown(r#"{"rateLimitsByLimitId":[],"rateLimits":{"primary":{"usedPercent":20}}}"#);
}

#[test]
fn an_unreadable_limit_flag_cannot_authorize_a_send() {
    unknown(r#"{"rateLimits":{"primary":{"usedPercent":20},"spendControlReached":"true"}}"#);
    unknown(r#"{"rateLimits":{"primary":{"usedPercent":20},"rateLimitReachedType":true}}"#);
}

#[test]
fn a_new_limit_kind_is_not_free() {
    unknown(r#"{"rateLimits":{"primary":{"usedPercent":20},"rateLimitReachedType":"new_cap"}}"#);
}

#[test]
fn an_extra_window_is_not_free() {
    unknown(
        r#"{"rateLimitsByLimitId":{"codex":{"primary":{"usedPercent":20},"daily":{"usedPercent":100}}}}"#,
    );
    unknown(r#"{"rateLimits":{"secondary":{"usedPercent":1},"windows":[{"usedPercent":100}]}}"#);
}

#[test]
fn all_null_stays_unknown_but_one_empty_bucket_does_not_hide_exposed_windows() {
    let raw = r#"{"rateLimitsByLimitId":{"premium":{"primary":null,"secondary":null}}}"#;
    unknown(raw);
    let parsed = parse_usage(&from_str(raw).unwrap()).unwrap();
    assert_eq!(
        parsed.get("reason"),
        Some(&Value::from("usage_no_exposed_windows"))
    );
    let exposed = r#"{"rateLimitsByLimitId":{"premium":{"primary":null,"secondary":null},"codex":{"primary":{"usedPercent":10},"credits":{"balance":3}}}}"#;
    assert_eq!(
        parse_usage(&from_str(exposed).unwrap())
            .unwrap()
            .get("available"),
        Some(&Value::Bool(true))
    );
}
