//! A different writer changes only the engine of the home that saw it.
use super::*;

pub struct HomeTransport {
    transport: Arc<Transport>,
    default: String,
    alternate: Stamp,
    may_act: Box<dyn Fn(&Codex) -> bool>,
    due: f64,
    wait: f64,
}

impl HomeTransport {
    pub fn new(transport: Arc<Transport>, may_act: impl Fn(&Codex) -> bool + 'static) -> Self {
        let default = held(&transport).codex_exe.clone();
        Self {
            transport,
            default,
            alternate: None,
            may_act: Box::new(may_act),
            due: 0.0,
            wait: ELSEWHERE_FIRST_WAIT,
        }
    }
}

impl HomeBackend for HomeTransport {
    fn app_identity(&mut self) -> Res<Value> {
        held(&self.transport)
            .app_identity()
            .map(|found| found.unwrap_or(Value::Null))
            .map_err(|error| codex_failed(&error))
    }

    fn refresh(&mut self, now: f64, rebuild: &mut dyn FnMut() -> Res<()>) -> Res<()> {
        // A worker keeps this inner Arc from preparation through the launch guard.
        if now < self.due || Arc::strong_count(&self.transport.0) != 1 {
            return Ok(());
        }
        let mut backend = held(&self.transport);
        if backend.named_engine {
            return Ok(());
        }
        // The dispatch gate can prevent a blocked build from ever seeing
        // that another build now holds the conversation.
        let reset = self.alternate.is_some()
            && (file_stamp(&backend.codex_exe) != self.alternate || !(self.may_act)(&backend));
        if !reset && !backend.home_writer_pending() {
            if self.alternate.is_some() {
                self.due = now + ELSEWHERE_FIRST_WAIT;
            }
            return Ok(());
        }
        self.due = now + self.wait;
        self.wait = (self.wait * 2.0).min(ELSEWHERE_LONGEST_WAIT);
        let next = if reset {
            let next = at(&backend, &self.default);
            if next.codex_home != backend.codex_home || next.codex_exe != self.default {
                return Ok(());
            }
            next
        } else {
            let config = car_config::Os::here(false, Arc::new(crate::app::Probe));
            let Some(next) = backend.home_writer(&config) else {
                return Ok(());
            };
            next
        };
        let alternate = if normcase(&next.codex_exe) == normcase(&self.default) {
            None
        } else {
            let Some(stamp) = file_stamp(&next.codex_exe) else {
                return Ok(());
            };
            if !(self.may_act)(&next) {
                return Ok(());
            }
            Some(stamp)
        };
        // The new engine shares this transport. Build it first so a failure
        // cannot expose the next backend to the old engine's cached permission.
        drop(backend);
        rebuild()?;
        *held(&self.transport) = next;
        self.alternate = alternate;
        if !reset {
            self.wait = ELSEWHERE_FIRST_WAIT;
        }
        Ok(())
    }
}

fn at(old: &Codex, path: &str) -> Codex {
    Codex::new(
        Arc::clone(&old.system),
        &old.codex_home,
        path,
        true,
        &old.product_version,
    )
}

impl Joined {
    pub(super) fn home_transport(&self, transport: Arc<Transport>) -> HomeTransport {
        let evaluator = Rc::clone(&self.compat);
        HomeTransport::new(transport, move |backend| {
            evaluator.borrow().as_ref().is_some_and(|e| {
                matches!(
                    e.acting_for(backend),
                    "verified" | "checked" | "structurally_compatible"
                )
            })
        })
    }

    // The evaluator already loaded the registry for this tick. Weigh a different
    // version against that same data without publishing another home's report.
    pub(super) fn home_compatibility(
        &self,
        given: &mut Given,
        backend: &Arc<Transport>,
        exe: &str,
    ) {
        let ordinary = given.engine_state.take().expect("joined engine");
        let evaluator = Rc::clone(&self.compat);
        let transport = Arc::clone(backend);
        let default = normcase(exe);
        given.engine_state = Some(Box::new(move || {
            let backend = held(&transport);
            if normcase(&backend.codex_exe) == default {
                return ordinary();
            }
            Ok(Value::from(
                evaluator
                    .borrow()
                    .as_ref()
                    .map_or("unknown", |e| e.acting_for(&backend)),
            ))
        }));
    }
}
