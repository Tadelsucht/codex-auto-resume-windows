//! Same main, new server, old lock directory. Only synthetic FILETIMEs and scratch files.
use super::{Backend, Stand, THREAD, main_path, row};
use std::{fs, os::windows::fs::MetadataExt, path::Path, sync::Arc};

pub fn check(home: &Path, engine: &str) {
    let folder = home.join("thread-writer-locks");
    let lock = folder.join(format!("{THREAD}.lock"));
    let other = folder.join("0a1b2c3d-0001-7000-8000-000000000002.lock");
    fs::write(&other, []).unwrap();
    let started = [&folder, &lock, &other]
        .map(|p| {
            let m = fs::metadata(p).unwrap();
            m.creation_time().max(m.last_write_time()) as i64
        })
        .into_iter()
        .max()
        .unwrap()
        + 1;
    let mut stand = Stand::new(
        vec![
            row(10, 1, &main_path("26.1215.5372.0"), 100, true),
            row(21, 10, engine, 120, false),
            row(20, 10, engine, started, false),
        ],
        &[20],
    );
    stand.signed_engines.push(engine.into());
    let stand = Arc::new(stand);
    let look = || {
        let mut backend = Backend::new(stand.clone(), &home.to_string_lossy(), engine, true, "1");
        let app = backend.recovery_identity(None).unwrap();
        backend.loaded(THREAD, &app).unwrap()
    };
    fs::write(folder.join("new-format.lock"), []).unwrap();
    assert_eq!(look(), "unknown");
    for owner in [(21, 120), (20, started - 1)] {
        stand.set_lock(&other.to_string_lossy(), vec![owner]);
        assert_eq!(look(), "unknown");
    }
    stand.set_lock(&other.to_string_lossy(), vec![(20, started)]);
    assert_eq!(look(), "notLoaded");
    stand.set_lock(&other.to_string_lossy(), vec![]);
    fs::File::options()
        .write(true)
        .open(&other)
        .unwrap()
        .set_modified(std::time::SystemTime::now() + std::time::Duration::from_secs(1))
        .unwrap();
    assert_eq!(look(), "notLoaded");
}
