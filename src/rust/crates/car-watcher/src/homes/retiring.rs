use super::*;
pub(super) fn in_flight(store: &Store, key: &str, now: f64) -> Res<bool> {
    let watched: Vec<_> = WATCHED
        .iter()
        .chain(OBSERVING)
        .map(|s| (*s).to_owned())
        .collect();
    for row in store.records_in(&watched, Some(key))? {
        if follow(&row, now)? {
            return Ok(true);
        }
    }
    Ok(false)
}
fn follow(row: &Map, now: f64) -> Res<bool> {
    let state = row.get("state").cloned().unwrap_or(Value::Null);
    let queue = row.get("queue_id").cloned().unwrap_or(Value::Null);
    Ok(OBSERVING.iter().any(|s| car_machine::pyval::is(&state, s))
        || car_store::machine::may_be_queued(&state, &queue)?
        || car_machine::domain::states::still_followed(
            &Value::Object(row.clone()),
            &Value::Float(now),
            &Value::Float(car_store::actions::UNKNOWN_WINDOW),
        )
        .map_err(|class| Fault::named(class, ""))?)
}
#[test]
fn retiring_keeps_a_late_receipt_until_the_follow_boundary() {
    let row = Map::from([
        ("state".into(), "submission_unknown".into()),
        ("submitted_at".into(), 10.into()),
        ("queue_id".into(), Value::Null),
        ("detected_at".into(), 1.into()),
    ]);
    assert!(follow(&row, 86410.).unwrap());
    assert!(!follow(&row, 86411.).unwrap());
}

impl Homes {
    /// A removed folder can only reconcile. Recheck its identity before taking its lock.
    pub(super) fn resume_retiring(
        &mut self,
        app: &mut dyn HomesApp,
        store: &Rc<Store>,
        exe: Option<&str>,
        now: f64,
    ) -> Res<()> {
        if exe.is_none()
            || self
                .retirement_check
                .is_some_and(|at| now - at < RETRY_SECONDS)
        {
            return Ok(());
        }
        self.retirement_check = Some(now);
        let os = app.path_os();
        for (key, path) in store.watched_folders().unwrap_or_default() {
            if find(&self.previous, &key).is_some()
                || self.runs.iter().any(|run| run.key == key)
                || !in_flight(store, &key, app.now())?
            {
                continue;
            }
            let entry = Value::Object(Map::from([
                ("path".into(), path.as_str().into()),
                ("alias".into(), "retiring".into()),
            ]));
            if !configured::well_formed(&*os, &Value::Array(vec![entry]))
                || configured::key(&*os, &Str::from(path.as_str()))
                    .ok()
                    .as_ref()
                    != Some(&key)
            {
                continue;
            }
            match guarded(|| self.start(app, store, &key, &path, &Value::Null, exe)) {
                Ok("watched") => {
                    let run = self.runs.last_mut().expect("just started");
                    run.retiring = true;
                    run.engine.set_retiring(true);
                }
                Ok(_) => {}
                Err(failed) if failed.is_newer() => return Err(failed),
                Err(failed) => app.record_failure("retiring Codex home", &failed),
            }
        }
        Ok(())
    }
}
