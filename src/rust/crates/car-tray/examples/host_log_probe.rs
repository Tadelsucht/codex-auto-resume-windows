//! Test-only entry for tests/rustdiff/diffs_stdfix_host.py. No window or tray.
#![forbid(unsafe_code)]

use car_machine::json::Value;
use car_platform::ui::core_dll::Core;
use car_tray::{
    log::{self, Log},
    wire::{decode, encode, get, object, text},
};
use std::{
    env, fs,
    path::Path,
    sync::Arc,
    time::{Duration, Instant},
};

fn job(path: &Path) -> Value {
    decode(&fs::read_to_string(path).unwrap())
}

fn array(value: &Value) -> &[Value] {
    let Value::Array(items) = value else {
        panic!("array expected")
    };
    items
}

// Decode each message through the native wire independently. A lone
// surrogate rejects just that message, leaving the rest of the job intact.
fn line(value: &Value) -> Option<String> {
    let Value::Str(encoded) = value else {
        panic!("expected a JSON string")
    };
    match decode(encoded.as_str().unwrap()) {
        Value::Str(word) => Some(word.as_str().unwrap().to_owned()),
        Value::Null => None,
        _ => panic!("expected an encoded message"),
    }
}

fn notes(file: &Path) {
    for op in array(&job(file)) {
        let home = Path::new(text(op, "home"));
        assert!(home.starts_with(file.parent().unwrap()));
        let Some(message) = line(get(op, "text")) else {
            continue;
        };
        match text(op, "op") {
            "note" => log::note(home, &message),
            "complain" => log::complain(home, &format!("watcher launcher: {message}")),
            _ => panic!("unknown operation"),
        }
    }
}

fn appeared(home: &Path, message: &str, seconds: u64) -> bool {
    let end = Instant::now() + Duration::from_secs(seconds);
    let file = home.join("logs/auto-resume.log");
    while Instant::now() < end {
        if fs::read_to_string(&file).is_ok_and(|s| s.contains(message)) {
            return true;
        }
        std::thread::sleep(Duration::from_millis(50));
    }
    false
}

fn logs(home: &Path, task: &Value) {
    let image = env::current_exe().unwrap();
    assert_eq!(image.ancestors().nth(3), Some(home));
    let core = Arc::new(Core::load().unwrap());
    let surface = || {
        let path = home.to_owned();
        Log::start(core.clone(), move |line| {
            log::note(&path, &format!("watcher host: {line}"))
        })
    };
    let before = surface();
    for message in array(get(task, "before")).iter().filter_map(line) {
        before.write(message);
    }
    before.flush(Duration::from_secs(5));
    let args = vec!["--home".into(), home.to_str().unwrap().into(), "run".into()];
    let request = object([
        ("argv", Value::Array(args)),
        ("home", Value::Null),
        ("image", image.to_str().unwrap().into()),
    ]);
    let reply = core.start(&encode(&request).unwrap()).unwrap();
    assert_eq!(get(&decode(&reply), "ok"), &Value::Bool(true), "{reply}");
    let started = appeared(home, "watcher started (pid", 90);
    let sentinel = text(task, "sentinel");
    assert!(!sentinel.is_empty());
    let arrived = started && {
        let writer = surface();
        for message in array(get(task, "during")).iter().filter_map(line) {
            writer.write(message);
        }
        writer.write(sentinel);
        writer.flush(Duration::from_secs(5));
        appeared(home, sentinel, 60)
    };
    core.stop();
    assert!(
        started && arrived,
        "the watcher did not log the expected lines"
    );
}

fn main() {
    let args: Vec<_> = env::args().skip(1).collect();
    match args.as_slice() {
        [op, path] if op == "note" => notes(Path::new(path)),
        [op, home, path] if op == "log" => logs(Path::new(home), &job(Path::new(path))),
        _ => std::process::exit(2),
    }
}
