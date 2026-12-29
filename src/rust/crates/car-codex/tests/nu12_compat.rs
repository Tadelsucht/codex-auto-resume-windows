//! One process for the documented switch, independent of other compatibility fixtures.
use car_codex::{
    compat::{build_report, standing::*},
    documented,
};
use car_machine::{
    compat::loads,
    json::{Map, Value},
    vocab_gen::compat_model::CHECKS,
};

const KINDS: [(&str, &str); 3] = [
    ("state_schema", "documented_state_read"),
    ("history_schema", "documented_history_read"),
    ("queue_schema", "documented_queue_read"),
];

fn good() -> Map {
    CHECKS
        .iter()
        .map(|&key| (key.into(), Value::from(PASS)))
        .collect()
}

fn report(checks: &Map) -> Value {
    build_report(1.9e9, "unknown",
        loads(r#"{"found":true,"version":"0.999.0","signature":null,"path_digest":null,"candidates":1}"#).unwrap(),
        loads(r#"{"bundled":"ok","bundled_sequence":null,"cache":"absent","cache_sequence":null,"cache_origin":null,"fetched_at":null,"source":"none","expired":false}"#).unwrap(),
        checks, Value::Object(evaluate(checks,&Value::Null,&[])),None).unwrap()
}

fn bytes(checks: &Map) -> String {
    car_machine::json::to_string(&report(checks), &Default::default()).unwrap()
}

fn field<'a>(map: &'a Map, key: &str) -> &'a Map {
    let Value::Object(row) = &map[key] else {
        panic!("{key}")
    };
    row
}

static SWITCH: std::sync::Mutex<()> = std::sync::Mutex::new(());
fn rules(index: usize) {
    let _guard = SWITCH.lock().unwrap_or_else(|e| e.into_inner());
    documented::set_on(true);
    let (db, read) = KINDS[index];
    for database in [FAIL, PASS] {
        for verdict in [PASS, FAIL, UNKNOWN, UNAVAILABLE] {
            let mut checks = good();
            checks.insert(db.into(), Value::from(database));
            checks.insert(read.into(), Value::from(verdict));
            let capabilities = evaluate(&checks, &Value::Null, &[]);
            for (name, needs, _) in CAPABILITIES {
                let expected = if needs.is_empty() {
                    UNKNOWN
                } else if needs.contains(&db) && database == FAIL && verdict != PASS {
                    INCOMPATIBLE
                } else {
                    COMPATIBLE
                };
                assert_eq!(
                    field(&capabilities, name)["state"],
                    Value::from(expected),
                    "{name} {database} {verdict}"
                );
                if database == FAIL && verdict == PASS && needs.contains(&db) {
                    for &other in needs.iter().filter(|&&k| k != db) {
                        let mut broken = checks.clone();
                        broken.insert(other.into(), Value::from(FAIL));
                        assert_eq!(
                            field(&evaluate(&broken, &Value::Null, &[]), name)["state"],
                            Value::from(INCOMPATIBLE)
                        );
                    }
                }
            }
        }
    }
}

fn roundtrip(index: usize) {
    let _guard = SWITCH.lock().unwrap_or_else(|e| e.into_inner());
    documented::set_on(true);
    let (db, read) = KINDS[index];
    for verdict in [FAIL, UNKNOWN, UNAVAILABLE, PASS] {
        let mut checks = good();
        let ordinary = bytes(&checks);
        checks.insert(read.into(), Value::from(verdict));
        assert_eq!(bytes(&checks), ordinary);
        checks.insert(db.into(), Value::from(FAIL));
        let result = report(&checks).into_object().unwrap();
        let kept = field(&result, "checks");
        assert_eq!(kept[db], Value::from(FAIL));
        assert_eq!(kept.get(read), Some(&Value::from(verdict)));
        assert_eq!(kept.len(), CHECKS.len() + 1);
    }
}

#[test]
fn state_rules() {
    rules(0);
}
#[test]
fn history_rules() {
    rules(1);
}
#[test]
fn queue_rules() {
    rules(2);
}
#[test]
fn state_report() {
    roundtrip(0);
}
#[test]
fn history_report() {
    roundtrip(1);
}
#[test]
fn queue_report() {
    roundtrip(2);
}

#[test]
fn ordinary_reports_keep_every_byte() {
    let _guard = SWITCH.lock().unwrap_or_else(|e| e.into_inner());
    let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../../../tests/golden/bridge/compatibility.json");
    let data = loads(&std::fs::read_to_string(path).unwrap())
        .unwrap()
        .into_object()
        .unwrap();
    let Value::Array(cases) = &data["cases"] else {
        panic!()
    };
    let mut compared = 0;
    for case in cases {
        let Value::Object(case) = case else { panic!() };
        let Some(Value::Object(view)) = field(case, "reply").get("compatibility") else {
            continue;
        };
        let original = field(view, "checks");
        documented::set_on(false);
        let before = bytes(original);
        let mut extra = original.clone();
        for (_, read) in KINDS {
            extra.insert(read.into(), Value::from(PASS));
        }
        documented::set_on(true);
        assert_eq!(bytes(&extra), before);
        documented::set_on(false);
        for (db, _) in KINDS {
            extra.insert(db.into(), Value::from(FAIL));
        }
        let with = bytes(&extra);
        for (_, read) in KINDS {
            extra.shift_remove(read);
        }
        assert_eq!(with, bytes(&extra));
        compared += 1;
    }
    assert_eq!(compared, 3);
}

#[test]
fn all_read_combinations_keep_their_own_prerequisites() {
    let _guard = SWITCH.lock().unwrap_or_else(|e| e.into_inner());
    for enabled in [false, true] {
        documented::set_on(enabled);
        for mut combination in 0..6usize.pow(3) {
            let mut checks = good();
            let mut expected = good();
            for (db, read) in KINDS {
                let database = [PASS, FAIL][combination % 2];
                let answer = [PASS, FAIL, UNKNOWN][combination / 2 % 3];
                combination /= 6;
                checks.insert(db.into(), Value::from(database));
                checks.insert(read.into(), Value::from(answer));
                if database == FAIL && !(enabled && answer == PASS) {
                    expected.insert(db.into(), Value::from(FAIL));
                }
            }
            // The existing rule with only the satisfied prerequisites replaced.
            assert_eq!(
                evaluate(&checks, &Value::Null, &[]),
                evaluate(&expected, &Value::Null, &[])
            );
        }
    }
}
