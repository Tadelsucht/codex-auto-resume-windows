//! These checks run in fixr5_helper, whose executable can also serve as a scratch stdio engine.
use car_codex::documented::{self, Reader, Scope, Tables};
use car_codex::system::{System, object};
use car_codex::{Error, Result, pairing, paths::kind};
use car_machine::{
    compat::loads,
    json::{Map, Value, to_string},
    pyval,
};
use std::io::Write;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};

const ID: &str = super::THREAD;
const PRIVATE: &str = "private-iris-3793";
mod compare;
mod sqlite;

#[derive(Default)]
struct Clock(AtomicU64, std::sync::atomic::AtomicBool);
impl System for Clock {
    fn env(&self, _: &str) -> Option<String> {
        None
    }
    fn processes_named(&self, _: &[&str], _: &[&str]) -> Result<Vec<Value>> {
        panic!()
    }
    fn resource_users(&self, _: &[String]) -> Result<Vec<Value>> {
        panic!()
    }
    fn process_identity(&self, pid: &Value) -> Result<Value> {
        Ok(object(vec![
            ("pid", pid.clone()),
            ("created", Value::from(42)),
        ]))
    }
    fn signer(&self, _: &str) -> std::result::Result<String, Option<&'static str>> {
        Ok("OpenAI OpCo, LLC".to_owned())
    }
    fn own_pid(&self) -> i64 {
        i64::from(std::process::id())
    }
    fn monotonic(&self) -> f64 {
        let now = self.0.load(Ordering::SeqCst) as f64;
        if self.1.load(Ordering::SeqCst) && std::thread::current().name() == Some("read-idle") {
            now + 60.
        } else {
            now
        }
    }
    fn resolve(&self, text: &str) -> Option<String> {
        Some(text.to_owned())
    }
    fn restart_manager_available(&self) -> bool {
        false
    }
    fn package_roots(&self, _: &str) -> Result<Vec<String>> {
        Ok(vec![])
    }
}

fn record(home: &Path, line: &str) {
    let mut log = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(home.join("calls"))
        .unwrap();
    writeln!(log, "{line}").unwrap();
}

pub(super) fn server(home: &Path) {
    record(home, "start");
    let mut lines = std::io::stdin().lines();
    while let Some(Ok(line)) = lines.next() {
        let request = loads(&line).unwrap().into_object().unwrap();
        let method = pyval::text(&request["method"]).unwrap();
        record(home, method);
        let mode = std::fs::read_to_string(home.join("mode")).unwrap_or_default();
        if method == "initialized" {
            continue;
        }
        let Value::Object(params) = &request["params"] else {
            panic!()
        };
        let id = &request["id"];
        let result = if method == "initialize" {
            object(vec![
                (
                    "codexHome",
                    Value::from(if mode == "home" {
                        "."
                    } else {
                        home.to_str().unwrap()
                    }),
                ),
                (
                    "platformOs",
                    Value::from(if mode == "os" { "other" } else { "windows" }),
                ),
            ])
        } else {
            assert_eq!(pyval::text(&params["threadId"]), Some(ID));
            match mode.as_str() {
                "dies" if params.contains_key("cursor") => return,
                "dies" => {
                    println!(
                        "{}",
                        encode(object(vec![
                            ("id", id.clone()),
                            (
                                "result",
                                object(vec![
                                    ("data", Value::Array(vec![])),
                                    ("nextCursor", Value::lit("again"))
                                ])
                            )
                        ]))
                    );
                    continue;
                }
                "cut" => {
                    print!(r#"{{"id":2,"result":{{"data":[]"#);
                    return;
                }
                "oversize" => {
                    println!(
                        r#"{{"id":2,"result":{{"data":[],"nextCursor":null,"private":"{}"}}}}"#,
                        PRIVATE.repeat(70_000)
                    );
                    return;
                }
                "malformed" => {
                    println!(r#"{{"id":2,"result":{{"data":[]}}}}"#);
                    continue;
                }
                "refuse" => {
                    println!(
                        "{}",
                        encode(object(vec![
                            ("id", id.clone()),
                            ("error", Value::from(PRIVATE))
                        ]))
                    );
                    continue;
                }
                "ask" => {
                    println!(r#"{{"method":"unwanted","id":95}}"#);
                    let refusal = loads(&lines.next().unwrap().unwrap())
                        .unwrap()
                        .into_object()
                        .unwrap();
                    assert_eq!(refusal["id"], Value::from(95));
                    assert!(refusal.contains_key("error"));
                    record(home, "refused");
                }
                _ => {}
            }
            match mode.parse() {
                Ok(n) => sqlite::serve(home, n, method, params),
                Err(_) => object(vec![
                    ("data", Value::Array(vec![])),
                    ("nextCursor", Value::Null),
                ]),
            }
        };
        println!(
            "{}",
            encode(object(vec![("id", id.clone()), ("result", result)]))
        );
    }
    record(home, "end");
}

fn encode(value: Value) -> String {
    to_string(&value, &Default::default()).unwrap()
}

pub(super) fn run() {
    let world = super::World::new("nu12");
    let home = world.0.join("home");
    let engine = world.0.join("bin/codex.exe");
    let clock = Arc::new(Clock::default());
    let now = |t| clock.0.store(t, Ordering::SeqCst);
    let mode = |s| std::fs::write(home.join("mode"), s).unwrap();
    let count = |s: &str| {
        std::fs::read_to_string(home.join("calls"))
            .unwrap_or_default()
            .lines()
            .filter(|v| *v == s)
            .count()
    };
    let reader = Reader::new(
        clock.clone(),
        home.to_str().unwrap(),
        engine.to_str().unwrap(),
        "test",
    );
    let scope = Scope {
        threads: vec![ID.into()],
        after: None,
    };
    let read = || reader.tables(kind("queue").unwrap(), &scope);
    assert!(!documented::on());
    assert!(read().is_err());
    assert_eq!(count("start"), 0);
    documented::set_on(true);
    mode("ask");
    read().unwrap();
    assert_eq!(count("refused"), 1);
    assert_eq!(pairing::own_pids().len(), 1);
    now(59);
    read().unwrap();
    assert_eq!(count("start"), 1);
    now(119);
    read().unwrap();
    assert_eq!(count("end"), 1, "helper still open at idle deadline");
    assert_eq!(count("start"), 2);
    mode("refuse");
    for t in [120, 121, 122, 181, 182, 301, 302] {
        now(t);
        let error = read().unwrap_err();
        assert_eq!(error, Error::unavailable());
        assert!(!format!("{error:?} {error}").contains(PRIVATE));
        assert!(pairing::own_pids().is_empty());
        assert_eq!(
            count("start"),
            match t {
                120 => 2,
                121 => 3,
                122 | 181 => 4,
                182 | 301 => 5,
                _ => 6,
            }
        );
    }
    now(542);
    mode("ok");
    read().unwrap();
    drop(reader);
    assert_eq!(count("start"), 7);
    assert_eq!(count("end"), 7);
    assert!(pairing::own_pids().is_empty());
    let fresh = || {
        Reader::new(
            clock.clone(),
            home.to_str().unwrap(),
            engine.to_str().unwrap(),
            "test",
        )
    };
    for fault in ["home", "os", "dies", "cut", "oversize", "malformed"] {
        mode(fault);
        let reader = fresh();
        let before = count("thread/queue/list");
        let result = reader.tables(kind("queue").unwrap(), &scope);
        assert_eq!(result.unwrap_err(), Error::unavailable(), "{fault}");
        let asked = match fault {
            "home" | "os" => 0,
            "dies" => 2,
            _ => 1,
        };
        assert_eq!(count("thread/queue/list") - before, asked, "{fault}");
        assert!(pairing::own_pids().is_empty());
    }
    assert!(!format!("{:?}", car_codex::appserver::SAID.lock().unwrap()).contains(PRIVATE));
    // Advance only the waiting worker's clock. Nobody ever calls tables again.
    clock.1.store(true, Ordering::SeqCst);
    mode("ok");
    let idle = fresh();
    idle.tables(kind("queue").unwrap(), &scope).unwrap();
    let until = std::time::Instant::now() + std::time::Duration::from_secs(10);
    while !pairing::own_pids().is_empty() && std::time::Instant::now() < until {
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    assert!(
        pairing::own_pids().is_empty(),
        "no further read should be necessary to close"
    );
    drop(idle);
    drop(world);
    compare::cases();
    documented::set_on(false);
}
