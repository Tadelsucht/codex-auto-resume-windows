use super::*;

fn failures(source: &LocalSource) -> Result<Vec<Map>> {
    source.latest_failures(&Value::from(1700000000), &BTreeSet::new(), false, false)
}
fn files(home: &Home, n: usize) -> Vec<String> {
    (0..n)
        .map(|i| {
            let id = format!("1a1b2c3d-0001-7000-8000-{i:012x}");
            let file = home.session(&id);
            std::fs::File::options()
                .write(true)
                .open(file)
                .unwrap()
                .set_modified(std::time::UNIX_EPOCH + Duration::from_secs(1699999999 + i as u64))
                .unwrap();
            id
        })
        .collect()
}
#[test]
fn all_45_once_newest_first_nothing_on_partial_round() {
    let (home, source, fake) = ready();
    home.conversation();
    let ids = files(&home, 46);
    wait(&fake, || failures(&source));
    assert!(failures(&source).is_err());
    assert!(failures(&source).is_err());
    assert_eq!(failures(&source), Ok(vec![]));
    let calls = fake.calls.lock().unwrap();
    assert_eq!(
        calls
            .iter()
            .map(|(_, s)| s.threads.len())
            .collect::<Vec<_>>(),
        [20, 20, 5]
    );
    assert_eq!(
        calls
            .iter()
            .flat_map(|(_, s)| s.threads.clone())
            .collect::<Vec<_>>(),
        ids[1..].iter().rev().cloned().collect::<Vec<_>>()
    );
}
#[test]
fn a_failure_on_page_one_is_still_there_on_page_three() {
    let (home, source, fake) = ready();
    home.eligible();
    files(&home, 45);
    fake.failed_last.store(true, Relaxed);
    wait(&fake, || failures(&source));
    assert!(failures(&source).is_err());
    assert!(failures(&source).is_err());
    let rows = failures(&source).unwrap();
    assert_eq!(rows.len(), 1);
    assert_eq!(rows[0]["thread_id"], Value::from(ID));
    assert_eq!(rows[0]["ordinal"], Value::Null);
    assert_eq!(rows[0]["category"], Value::from(failures::USAGE_LIMIT));
    assert!(detect(&Value::Object(rows[0].clone())).unwrap().is_none());
}
#[test]
fn a_refused_page_does_not_advance_the_cursor() {
    let (home, source, fake) = ready();
    home.conversation();
    files(&home, 25);
    wait(&fake, || failures(&source));
    assert!(failures(&source).is_err());
    fake.refuse.store(true, Relaxed);
    assert!(failures(&source).is_err());
    fake.refuse.store(false, Relaxed);
    assert!(failures(&source).unwrap().is_empty());
    let calls = fake.calls.lock().unwrap();
    assert_eq!(calls.len(), 3);
    assert_eq!(calls[1].1, calls[2].1);
}
#[test]
fn passed_and_stalls_have_their_own_windows() {
    let (home, source, fake) = ready();
    home.conversation();
    files(&home, 25);
    wait(&fake, || failures(&source));
    let passed = || {
        source.passed_over(
            &Value::from(1700000020),
            &Value::from(1700000000),
            false,
            &BTreeSet::new(),
            None,
            None,
        )
    };
    assert!(passed().is_err());
    let stalled = source.stalled_turns(
        &Value::from(1700000020),
        &Value::from(300),
        &Value::from(1700000500),
    );
    assert!(stalled.is_err(), "no documented item times");
    let all = passed().unwrap();
    assert!(matches!(&all["passed"],Value::Array(rows) if rows.len()==24));
    assert_eq!(
        fake.calls
            .lock()
            .unwrap()
            .iter()
            .map(|(_, s)| s.threads.len())
            .collect::<Vec<_>>(),
        [20, 4, 4]
    );
}
#[test]
fn a_missing_state_file_with_rollouts_can_switch() {
    let (home, source, fake) = ready();
    home.session(ID);
    wait(&fake, || source.thread_row(ID));
    assert!(source.thread_row(ID).unwrap().is_some());
}
#[test]
fn activity_keeps_old_requested_ids_and_never_claims_an_idle_partial() {
    let (home, source, fake) = ready();
    home.conversation();
    home.make("thread_history",&format!("{HISTORY}; CREATE TABLE thread_history_projection_state(thread_id,next_rollout_byte_offset)"));
    let ids = files(&home, 25);
    let check = || {
        source
            .activity(
                &ids[..1],
                &Value::from(1700000024),
                &Value::from(24),
                &Value::from(1700000000),
            )
            .unwrap()
    };
    for t in [0, 30, 60] {
        fake.now.store(t, Relaxed);
        assert_eq!(check()["queued"], Value::Null);
    }
    let calls = fake.calls.lock().unwrap();
    assert_eq!(calls.len(), 1);
    assert_eq!(calls[0].0, "queue");
    assert_eq!(calls[0].1.threads.len(), 20);
}

#[test]
fn a_narrower_window_never_asks_about_expired_files() {
    let (home, source, fake) = ready();
    home.conversation();
    let ids = files(&home, 30);
    wait(&fake, || failures(&source));
    assert!(failures(&source).is_err());
    let _ = source.latest_failures(&Value::from(1700000020), &BTreeSet::new(), false, false);
    let calls = fake.calls.lock().unwrap();
    assert_eq!(
        calls[1].1.threads,
        ids[21..].iter().rev().cloned().collect::<Vec<_>>()
    );
}
#[test]
fn a_split_before_the_window_does_not_block_today() {
    let (home, source, fake) = ready();
    home.conversation();
    home.session(ID);
    let old = home.session(&format!("{ID}_{PERSON}"));
    std::fs::File::options()
        .write(true)
        .open(old)
        .unwrap()
        .set_modified(std::time::UNIX_EPOCH + Duration::from_secs(1600000000))
        .unwrap();
    wait(&fake, || failures(&source));
    assert_eq!(failures(&source), Ok(vec![]));
    assert_eq!(fake.calls.lock().unwrap()[0].1.threads, [ID]);
}
#[test]
fn boot_margin_is_in_the_activity_scope() {
    let (home, source, fake) = ready();
    home.conversation();
    home.make("thread_history",&format!("{HISTORY}; CREATE TABLE thread_history_projection_state(thread_id,next_rollout_byte_offset)"));
    let ids = files(&home, 9);
    for t in [0, 30, 60] {
        fake.now.store(t, Relaxed);
        source
            .activity(
                &[],
                &Value::from(1700000024),
                &Value::from(24),
                &Value::from(1700000005),
            )
            .unwrap();
    }
    assert_eq!(
        fake.calls.lock().unwrap()[0].1.threads,
        ids[1..].iter().rev().cloned().collect::<Vec<_>>()
    );
}

#[test]
fn widening_a_window_cannot_hide_an_earlier_failure_on_the_first_page() {
    let (home, source, fake) = ready();
    home.eligible();
    for i in 0..30 {
        home.session(&format!("1a1b2c3d-0001-7000-8000-{i:012x}"));
    }
    let file = home.session(ID);
    std::fs::File::options()
        .write(true)
        .open(file)
        .unwrap()
        .set_modified(std::time::UNIX_EPOCH + Duration::from_secs(2000000000))
        .unwrap();
    fake.failed_last.store(true, Relaxed);
    wait(&fake, || failures(&source));
    let narrow =
        || source.latest_failures(&Value::from(1700000002), &BTreeSet::new(), false, false);
    assert!(narrow().is_err());
    // All candidate files remain in both windows, but the SQL now covers more turns.
    assert!(failures(&source).is_err());
    let answers = failures(&source).unwrap();
    assert_eq!(answers.len(), 1);
    assert_eq!(answers[0]["turn_id"], Value::from(FAILED));
}

#[test]
fn unavailable_file_scope_keeps_the_original_refusal() {
    let (home, source, fake) = ready();
    home.conversation();
    wait(&fake, || failures(&source));
    assert_eq!(failures(&source), Err(LocalSource::unsupported("history")));
    assert!(fake.calls.lock().unwrap().is_empty());
}

#[test]
fn missing_item_times_still_let_the_next_look_visit_the_tail() {
    let (home, source, fake) = ready();
    home.conversation();
    files(&home, 26);
    wait(&fake, || failures(&source));
    for _ in 0..2 {
        assert!(
            source
                .stalled_turns(
                    &Value::from(1700000000),
                    &Value::from(300),
                    &Value::from(1700000500)
                )
                .is_err()
        );
    }
    let calls = fake.calls.lock().unwrap();
    assert_eq!(
        calls
            .iter()
            .map(|(_, s)| s.threads.len())
            .collect::<Vec<_>>(),
        [20, 5]
    );
}
