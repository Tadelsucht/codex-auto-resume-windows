//! Keep the database gates in step with saved settings and managed policy.
use super::*;

impl App {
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
