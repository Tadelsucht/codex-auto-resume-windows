//! The old reader derives a waiting id from the current role alone.
use super::*;
use car_machine::json::Value;

fn waiting(name: &str, promoted: bool) -> World {
    let mut w = World::new(name, &|_, _, _| Arc::new(car_policy::plug::Guarded::null()));
    if promoted {
        additional(&mut w);
    } else {
        w.engine.default_home_key = "a".repeat(64);
        w.store.prepare_folders().unwrap();
    }
    let thread = w.new_conversation();
    w.codex(|home| home.fail_usage(&thread, BASE, BASE + 7200.));
    w.tick(1.);
    let id = w.record(&thread);
    let deadline = Value::Float(BASE + 14400.);
    assert!(
        w.store
            .postpone(&id, &thread, &deadline, BASE + 2., "gui")
            .unwrap()
            .0
    );
    w.engine.home_key.clear();
    w.engine.default_home_key = "a".repeat(64);
    w.tick(4.);
    let row = w.store.get(&id).unwrap().unwrap();
    assert_eq!(row["home_key"], Value::from(""));
    assert_eq!(w.store.schema_version().unwrap(), 6);
    let old = car_machine::domain::ids::interruption_id(
        &row["thread_id"],
        &row["turn_id"],
        &row["completed_at"],
        &row["ordinal"],
        &row["home_key"],
    )
    .unwrap();
    assert_eq!(old != id, promoted);
    w
}

#[test]
fn an_older_reader_cannot_take_over_a_promoted_wait() {
    let _guard = private();
    let w = waiting("promoted-wait", true);
    let dir = installation(&w, "older");
    fs::write(dir.parent().unwrap().join(MARKER), "").unwrap();
    let db = dir.join("state.sqlite");
    let before = fs::read(&db).unwrap();
    assert_eq!(command(&dir, &["prepare-change", "schema5"]).0, 1);
    assert_eq!(direct(&dir).0, 1);
    assert_eq!(fs::read(&db).unwrap(), before);
    assert_eq!(
        sign_in(&dir).unwrap().pending().unwrap(),
        w.store.pending().unwrap()
    );
}

#[test]
fn a_compatible_default_wait_keeps_its_proven_folder_on_return() {
    let _guard = private();
    let w = waiting("compatible-wait", false);
    let dir = installation(&w, "older");
    to_five(&dir);
    // A completed replacement retires the record. The earlier reader's
    // six tables are all the returning watcher has to work with in state.
    fs::remove_file(dir.parent().unwrap().join(".codex-auto-resume-pick.json")).unwrap();
    let store = sign_in(&dir).unwrap();
    let rows = store.pending().unwrap();
    assert_eq!(rows, w.store.pending().unwrap());
    assert_eq!(store.default_owner(&rows[0]), Some("a".repeat(64)));
}

#[test]
fn unavailable_home_notes_do_not_block_a_compatible_wait() {
    let _guard = private();
    let w = waiting("compatible-held", false);
    let dir = installation(&w, "notes");
    let notes = dir.join("default-home.txt");
    fs::create_dir(&notes).unwrap();
    to_five(&dir);
    assert!(notes.is_dir());
    let restored = sign_in(&dir).unwrap();
    let rows = restored.pending().unwrap();
    assert_eq!(rows, w.store.pending().unwrap());
    assert_eq!(restored.default_owner(&rows[0]), Some("a".repeat(64)));
}
