//! Two homes, two desktop writers. Only scratch copies of this test answer probes.
#[path = "../../car-codex/tests/support/desktop.rs"]
mod desktop;

use car_codex::transport::Backend;
use car_machine::json::Value;
use car_watcher::homes::HomeBackend;
use car_watcher::join::{codex::Transport, maker::HomeTransport};
use desktop::{Stand, home, main_path, row};
use std::{fs, path::PathBuf, sync::Arc};

const THREAD: &str = "0a1b2c3d-0001-7000-8000-000000000001";
struct Scratch(PathBuf);
impl Drop for Scratch {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.iter().any(|a| a == "--version") {
        println!("codex-cli 0.0.0-home");
        return;
    }
    if args.iter().any(|a| a == "--help") {
        println!("Usage: codex queue --thread <THREAD> --message <MESSAGE>");
        return;
    }
    assert!(!args.iter().any(|a| a == "queue" || a == "app-server"));
    for name in ["codex.exe", "writer.exe", "updated\\codex.exe"] {
        check(name);
    }
}

fn check(name: &str) {
    let first = Scratch(home());
    let second = Scratch(home());
    let root = &first.0;
    let home = second.0.to_string_lossy();
    fs::create_dir(root.join("updated")).unwrap();
    let image = |name: &str| {
        let path = root.join(name);
        fs::copy(std::env::current_exe().unwrap(), &path).unwrap();
        path.to_string_lossy().into_owned()
    };
    let exe = image("codex.exe");
    let writer = image(name);
    let locks = second.0.join("thread-writer-locks");
    fs::create_dir(&locks).unwrap();
    let lock = locks.join(format!("{THREAD}.lock"));
    fs::write(&lock, []).unwrap();
    let mut system = Stand::new(
        vec![
            row(10, 1, &main_path("26.1218.6710.0"), 100, true),
            row(20, 10, &exe, 110, true),
            row(30, 10, &writer, 120, true),
        ],
        &[30],
    );
    system.signed_engines = vec![exe.clone(), writer.clone()];
    system.set_lock(&lock.to_string_lossy(), vec![(30, 120)]);
    let system = Arc::new(system);
    let backend = Backend::new(system.clone(), &home, &exe, true, "1");
    let id = backend.object_id();
    let transport = Arc::new(Transport::new(backend));
    let mut run = HomeTransport::new(transport.clone());
    let look = || {
        transport
            .0
            .lock()
            .unwrap()
            .recovery_identity(Some(THREAD))
            .unwrap()
    };
    assert_eq!(look() == Value::Null, exe != writer);
    if name.starts_with("updated") {
        // A later home-wide check has no conversation ID, and may see no DB
        // holder. The next discovery can still reprove the original lock.
        system.holders.lock().unwrap().clear();
        assert_eq!(run.app_identity().unwrap(), Value::Null);
    }
    let before = system.reads.load(std::sync::atomic::Ordering::Relaxed);
    // Neither a pin nor an outstanding send may be redirected.
    transport.0.lock().unwrap().named_engine = true;
    run.refresh(0.0);
    assert_eq!(transport.0.lock().unwrap().object_id(), id);
    transport.0.lock().unwrap().named_engine = false;
    let worker = Arc::clone(&transport.0);
    run.refresh(0.0);
    assert_eq!(worker.lock().unwrap().object_id(), id);
    drop(worker);
    if name == "writer.exe" {
        system.set_lock(&lock.to_string_lossy(), vec![]);
        run.refresh(0.0);
        assert_eq!(transport.0.lock().unwrap().object_id(), id);
        system.set_lock(&lock.to_string_lossy(), vec![(30, 120)]);
        run.refresh(1.0);
        assert_eq!(transport.0.lock().unwrap().object_id(), id);
    }
    run.refresh(60.0);
    if exe == writer {
        assert_eq!(
            before,
            system.reads.load(std::sync::atomic::Ordering::Relaxed)
        );
    }
    {
        let mut selected = transport.0.lock().unwrap();
        assert!(selected.codex_exe.eq_ignore_ascii_case(&writer), "{name}");
        assert_eq!(selected.object_id() == id, exe == writer);
        assert!(selected.require_holder);
        assert_eq!(selected.codex_home, home);
        let app = selected.recovery_identity(Some(THREAD)).unwrap();
        assert_ne!(app, Value::Null);
        assert_eq!(selected.loaded(THREAD, &app).unwrap(), "loaded");
    }
    system.set_lock(&lock.to_string_lossy(), vec![(30, 121)]);
    let mut selected = transport.0.lock().unwrap();
    let app = selected.recovery_identity(Some(THREAD)).unwrap();
    assert_ne!(selected.loaded(THREAD, &app).unwrap(), "loaded");
}
