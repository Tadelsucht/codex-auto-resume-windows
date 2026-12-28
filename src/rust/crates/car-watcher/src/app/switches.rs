//! Keep the database gates in step with saved settings and managed policy.
use super::*;

impl App {
    /// A settings change (including removal) during a long look must be
    /// applied before a launch. Only stat the file at the final consent.
    pub(super) fn stop_check(&self) -> Box<dyn Fn(bool) -> bool> {
        let stop = self.stop.clone();
        let events = self.events.clone();
        let file = self.paths.path(Which::SettingsFile).to_owned();
        let seen = self.settings_stamp.clone();
        Box::new(move |launching| {
            (launching
                && !car_policy::settings::stamp(&file).is_ok_and(|stamp| Some(stamp) == seen.get()))
                || events.stop_asked()
                || stop.as_ref().is_some_and(|s| s.wait(0.))
        })
    }

    /// `_observe_only(engine)`: Observe only written into the state as the settings file says it; a write that
    /// fails is recorded and changes nothing that is sent.
    pub(super) fn observe_only(&self, store: &Store) {
        let result = crate::fail::guarded(|| {
            let file = self.paths.path(Which::SettingsFile);
            let _lock = car_policy::settings::hold(file)
                .map_err(|_| Fault::named("OSError", "settings busy"))?;
            let saved = car_policy::settings::read(&*self.os, file)
                .map_err(|_| Fault::named("OSError", "settings unreadable"))?;
            let values = managed::clamp(&saved, &self.managed);
            store.set_observe_only(matches!(
                values.get("observe_only"),
                Some(Value::Bool(true))
            ))?;
            Ok(())
        });
        if let Err(failed) = result {
            self.record_failure("observe-only switch", &failed);
        }
    }

    /// `_managed_pause(engine)`: an administrator's DisableAutoResume written into the state as a Pause.
    pub(super) fn managed_pause(&mut self, store: &Store) {
        if !self.managed.disable_auto_resume {
            return;
        }
        let result = crate::fail::guarded(|| {
            if store.settings_facts()?.enabled {
                store.set_enabled(false, crate::clock::wall())?;
                self.info(
                    "auto-resume paused: an administrator's policy key says so (DisableAutoResume)",
                );
            }
            Ok(())
        });
        if let Err(failed) = result {
            self.record_failure("administrator's pause", &failed);
        }
    }
}
