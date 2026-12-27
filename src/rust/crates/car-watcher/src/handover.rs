//! One bounded pass for the outgoing installation. Only the watcher may use the queue.
//! No detection, dispatch, settings change or persistent watcher is started here.
use std::rc::Rc;
use std::sync::Arc;
use std::time::{Duration, Instant};

use car_machine::vocab_gen::domain_states::WATCHED;
use car_policy::plug::Guarded;
use car_store::{
    Store,
    downgrade::{Outgoing, outgoing},
};

use crate::homes::{Homes, HomesApp};
use crate::watchloop::World;

pub fn prepare(
    paths: car_config::Paths,
    project_root: &str,
    codex_home: &str,
    codex_exe: Option<&str>,
    plug: Arc<Guarded>,
    host: Arc<dyn car_control::host::Host>,
    older: bool,
) -> bool {
    let deadline = Instant::now() + Duration::from_secs(50);
    let state = std::path::PathBuf::from(&paths.state_dir);
    let inspect = || outgoing(&state, &crate::app::Probe, older);
    let clear = match inspect() {
        Ok(Outgoing::Idle) => true,
        Ok(Outgoing::InFlight)
            if plug.held().damaged().is_none()
                && plug.edition() == car_policy::plug::Edition::Advanced =>
        {
            false
        }
        _ => return false,
    };
    if clear && !older {
        return true;
    }
    match state.join("state.sqlite").try_exists() {
        Ok(true) => {}
        Ok(false) => {
            return clear && matches!(state.join("usage-answers.sqlite").try_exists(), Ok(false));
        }
        Err(_) => return false,
    }
    let Ok(store) = Store::open(&state, Arc::new(crate::app::Probe)) else {
        return false;
    };
    if older && store.finish_usage_requests().is_err() {
        return false;
    }
    let store = Rc::new(store);
    let mut count = 0;
    let Ok(rows) = store.records_where(WATCHED, None, &mut |row| {
        if !older || !car_scheduler::watch::fingerprinted(row) {
            return false;
        }
        count += 1;
        count <= 32
    }) else {
        return false;
    };
    if count > 32 || Instant::now() >= deadline {
        return false;
    }
    if rows.is_empty() && clear {
        return true;
    }
    let mut app = crate::cliengine::joined_app(
        paths,
        project_root,
        codex_home,
        codex_exe,
        plug,
        host,
        false,
    );
    if app.enter_home_lock().is_err() {
        return false;
    }
    let Ok(mut engine) = app.engine(&store) else {
        return false;
    };
    let mut homes = Homes::new();
    let done = rows.iter().all(|row| {
        if Instant::now() >= deadline {
            return false;
        }
        let Some(key) = row.get("home_key").and_then(car_machine::pyval::text) else {
            return false;
        };
        if key.is_empty() {
            return engine.handover(Some(row), deadline);
        }
        if !homes.runs.iter().any(|run| run.key == key) {
            let Some((_, (path, alias))) =
                Homes::configured(&app).into_iter().find(|(k, _)| k == key)
            else {
                return false;
            };
            let exe = app.default_codex_exe();
            if !matches!(
                homes.start(&mut app, &store, key, &path, &alias, exe.as_deref()),
                Ok("watched")
            ) {
                return false;
            }
        }
        homes
            .runs
            .iter_mut()
            .any(|run| run.key == key && run.engine.handover(Some(row), deadline))
    });
    let done = done
        && (clear
            || (Instant::now() < deadline
                && engine.handover(None, deadline)
                && matches!(inspect(), Ok(Outgoing::Idle))));
    homes.close(&mut app);
    app.exit_home_lock();
    done && Instant::now() < deadline
}
