use super::super::standing::{READ_CHECKS, UNKNOWN, failed};
use super::*;

type Verdicts = [&'static str; 3];

pub(in crate::compat) fn documented_checks(checks: &mut Map, backend: Option<&Backend>) {
    add(checks, crate::documented::on(), || {
        backend.and_then(verdicts).unwrap_or([UNKNOWN; 3])
    });
}

fn add(checks: &mut Map, enabled: bool, ask: impl FnOnce() -> Verdicts) {
    if !enabled || !READ_CHECKS.iter().any(|&(db, _)| failed(checks, db)) {
        return;
    }
    for ((db, read), result) in READ_CHECKS.into_iter().zip(ask()) {
        if failed(checks, db) {
            put(checks, read, result);
        }
    }
}

fn judge(document: &Value) -> Verdicts {
    let Ok(client) = crate::schema::offered(document, "ClientRequest") else {
        return [UNKNOWN; 3];
    };
    if !crate::schema::whole(&client) {
        return [UNKNOWN; 3];
    }
    let offers = |method: &str| client.iter().any(|(name, _)| name == method.as_bytes());
    [
        offers("thread/read"),
        offers("thread/turns/list") && offers("thread/items/list"),
        offers("thread/queue/list"),
    ]
    .map(|yes| if yes { PASS } else { FAIL })
}

// Keep only three verdicts, including an unsuccessful attempt, per checked engine stamp.
#[derive(Default)]
struct Cache(Vec<(String, (u64, u64), Verdicts)>);

impl Cache {
    fn get(&mut self, exe: &str, stamp: (u64, u64), ask: impl FnOnce() -> Verdicts) -> Verdicts {
        if let Some((_, _, answers)) = self
            .0
            .iter()
            .find(|(path, at, _)| path == exe && *at == stamp)
        {
            return *answers;
        }
        let answers = ask();
        if self.0.len() >= 16 {
            self.0.remove(0);
        }
        self.0.push((exe.to_owned(), stamp, answers));
        answers
    }
}

fn verdicts(backend: &Backend) -> Option<Verdicts> {
    use crate::compat::files::stamp;
    static CACHE: std::sync::Mutex<Cache> = std::sync::Mutex::new(Cache(Vec::new()));
    let checked = backend.last_checks()?;
    let exe = &backend.codex_exe;
    if !pyval::is(checked.get("official_location")?, PASS)
        || !pyval::is(checked.get("version_runs")?, PASS)
    {
        return None;
    }
    let at = stamp(exe).ok()??;
    if checked.get("signature")?
        != &Value::Array(vec![Value::from(at.0 as i64), Value::from(at.1 as i64)])
    {
        return None;
    }
    let answers = CACHE.try_lock().ok()?.get(exe, at, || {
        crate::schema::ask_schema_with(backend, judge)
            .1
            .unwrap_or([UNKNOWN; 3])
    });
    (stamp(exe).ok()?? == at).then_some(answers)
}

#[cfg(test)]
mod tests {
    use super::*;
    use car_machine::compat::loads;

    #[test]
    fn one_attempt_per_engine_stamp_even_if_unavailable() {
        let mut cache = Cache::default();
        for n in 0..32 {
            for exe in ["one", "two"] {
                let expected = if exe == "one" {
                    [UNKNOWN; 3]
                } else {
                    [PASS; 3]
                };
                assert_eq!(cache.get(exe, (5, n), || expected), expected);
                assert_eq!(cache.get(exe, (5, n), || panic!("asked again")), expected);
                assert!(cache.0.len() <= 16);
            }
        }
    }

    #[test]
    fn only_failed_databases_ask_and_all_share_one_answer() {
        for mask in 0..8 {
            let mut checks = Map::new();
            for (i, (db, _)) in READ_CHECKS.iter().enumerate() {
                put(
                    &mut checks,
                    db,
                    if mask & (1 << i) != 0 { FAIL } else { PASS },
                );
            }
            let before = checks.clone();
            add(&mut checks, false, || panic!("disabled"));
            assert_eq!(checks, before);
            let mut asked = 0;
            let answers = [PASS, FAIL, UNKNOWN];
            add(&mut checks, true, || {
                asked += 1;
                answers
            });
            assert_eq!(asked, usize::from(mask != 0));
            for (i, (db, read)) in READ_CHECKS.into_iter().enumerate() {
                assert_eq!(checks[db], before[db]);
                let want = (mask & (1 << i) != 0).then(|| Value::from(answers[i]));
                assert_eq!(checks.get(read), want.as_ref());
            }
        }
        for other in [NOT_APPLICABLE, UNAVAILABLE, UNKNOWN] {
            let mut checks = Map::new();
            put(&mut checks, "history_schema", other);
            add(&mut checks, true, || panic!("not a failure"));
            assert_eq!(checks.len(), 1);
        }
    }

    #[test]
    fn every_read_must_be_offered_by_a_whole_client_schema() {
        assert_eq!(judge(&Value::Null), [UNKNOWN; 3]);
        let reads = [
            "thread/read",
            "thread/turns/list",
            "thread/items/list",
            "thread/queue/list",
        ];
        for missing in 0..=4 {
            let mut names = vec!["initialize", "thread/resume", "turn/start"];
            for (i, method) in reads.iter().enumerate() {
                if i != missing {
                    names.push(method);
                }
            }
            let methods = names
                .iter()
                .map(|name| name.to_string())
                .chain((0..50).map(|i| format!("other/{i}")))
                .map(|name| {
                    r#"{"properties":{"method":{"enum":["METHOD"]}}}"#.replace("METHOD", &name)
                })
                .collect::<Vec<_>>()
                .join(",");
            let schema = loads(
                &r#"{"definitions":{"ClientRequest":{"oneOf":[METHODS]}}}"#
                    .replace("METHODS", &methods),
            )
            .unwrap();
            let mut expected = [PASS; 3];
            if missing < 4 {
                expected[[0, 1, 1, 2][missing]] = FAIL;
            }
            assert_eq!(judge(&schema), expected);
        }
    }
}
