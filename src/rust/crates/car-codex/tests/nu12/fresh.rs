use super::*;

#[test]
fn whole_second_is_not_the_earliest_instant_of_completion() {
    let db = Connection::open_in_memory().unwrap();
    let rows = sql::query(&db, "SELECT 1700000000,1700000001", &[]).unwrap();
    assert_eq!(older_than(&rows, 1700000002.5, 1000).unwrap(), Some(false));
}

fn path(home: &std::path::Path) -> std::path::PathBuf {
    home.join("sessions").join(format!("rollout-{ID}.jsonl"))
}

const ID: &str = "90000000-0000-7000-8000-000000000001";
struct Home(std::path::PathBuf);
impl Drop for Home {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}
fn setup() -> (Home, LocalSource, Connection) {
    static NEXT: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let root = std::env::temp_dir().join(format!(
        "nu12-witness-{}-{}",
        std::process::id(),
        NEXT.fetch_add(1, std::sync::atomic::Ordering::SeqCst)
    ));
    std::fs::create_dir(&root).unwrap();
    let home = Home(root);
    std::fs::create_dir(home.0.join("sessions")).unwrap();
    std::fs::write(path(&home.0), b"abc").unwrap();
    let state = Connection::open(home.0.join("state_1.sqlite")).unwrap();
    state
        .execute_batch(
            "CREATE TABLE threads(id,rollout_path,source,thread_source,archived,history_mode)",
        )
        .unwrap();
    state
        .execute(
            "INSERT INTO threads VALUES(?,?,'vscode','user',0,'paginated')",
            [ID, path(&home.0).to_str().unwrap()],
        )
        .unwrap();
    let source = LocalSource::new(
        Arc::new(crate::system::PolicyOs),
        home.0.to_str().unwrap(),
        None,
    )
    .unwrap();
    let db = Connection::open_in_memory().unwrap();
    db.execute_batch(
        "PRAGMA temp_store=MEMORY;
        CREATE TABLE thread_turns(thread_id,started_at,completed_at,status,rollout_ordinal)",
    )
    .unwrap();
    db.execute(
        "INSERT INTO thread_turns VALUES(?,1700000000,1700000001,'failed',2)",
        [ID],
    )
    .unwrap();
    (home, source, db)
}

#[test]
fn recent_rollout_blocks_a_stable_old_head() {
    let (_home, source, db) = setup();
    let walk = source.observe_rollout(ID).unwrap();
    assert_eq!(
        source
            .documented_fresh(&db, ID, 60000, Some(&walk))
            .unwrap(),
        Some(false)
    );
}

#[test]
fn changes_during_or_after_a_walk_invalidate_the_snapshot() {
    for during in [true, false] {
        let (home, source, db) = setup();
        let change = || std::fs::write(path(&home.0), b"abcd").unwrap();
        let walk = source.observe_rollout(ID).unwrap();
        if during {
            change();
        }
        let proof = Some(walk).filter(|w| w.unchanged(&source, ID));
        if !during {
            change();
        }
        assert_eq!(
            source.documented_fresh(&db, ID, 0, proof.as_ref()).unwrap(),
            None
        );
    }
}

#[test]
fn same_size_rewrite_future_file_and_lost_state_are_unknown() {
    use std::time::{Duration, SystemTime};
    let (home, source, db) = setup();
    let rollout = std::fs::OpenOptions::new()
        .write(true)
        .open(path(&home.0))
        .unwrap();
    let old = SystemTime::UNIX_EPOCH + Duration::from_secs(1700000000);
    rollout.set_modified(old).unwrap();
    let walk = source.observe_rollout(ID).unwrap();
    rollout.set_modified(old + Duration::from_secs(1)).unwrap();
    let proof = Some(walk).filter(|w| w.unchanged(&source, ID));
    assert_eq!(
        source.documented_fresh(&db, ID, 0, proof.as_ref()).unwrap(),
        None
    );
    rollout
        .set_modified(SystemTime::now() + Duration::from_secs(600))
        .unwrap();
    assert!(source.observe_rollout(ID).is_none());
    rollout.set_modified(old).unwrap();
    let walk = source.observe_rollout(ID).unwrap();
    let state = Connection::open(home.0.join("state_1.sqlite")).unwrap();
    state.execute_batch("DROP TABLE threads").unwrap();
    let proof = Some(walk).filter(|w| w.unchanged(&source, ID));
    assert_eq!(
        source.documented_fresh(&db, ID, 0, proof.as_ref()).unwrap(),
        None
    );
    assert!(source.observe_rollout(ID).is_none());
}

#[test]
fn only_a_followed_in_progress_turn_can_be_treated_as_cut_off() {
    let db = Connection::open_in_memory().unwrap();
    let check = |rows: &str| {
        let rows=sql::query(&db,&format!("SELECT column1 AS started_at,column2 AS completed_at,column3 AS status FROM (VALUES {rows})"),&[]).unwrap();
        older_than(&rows, 1700000010.0, 1000).unwrap()
    };
    assert_eq!(
        check("(1700000000,NULL,'inProgress'),(1700000003,1700000004,'failed')"),
        Some(true)
    );
    assert_eq!(
        check("(1700000000,NULL,'inProgress'),(1700000003,1700000009,'completed')"),
        Some(false)
    );
    assert_eq!(
        check("(1700000000,NULL,'inProgress'),(1700000003,NULL,'inProgress')"),
        None
    );
    assert_eq!(
        check("(1700000000,NULL,'failed'),(1700000003,1700000004,'failed')"),
        None
    );
    assert_eq!(
        check("(1700000003,NULL,'inProgress'),(1700000003,1700000004,'failed')"),
        None
    );
    assert_eq!(
        check("(1700000005,NULL,'inProgress'),(1700000003,1700000004,'failed')"),
        None
    );
    assert_eq!(
        check(
            "(1700000000,1700000009,'completed'),(1700000001,NULL,'inProgress'),(1700000003,1700000004,'failed')"
        ),
        Some(false)
    );
}
