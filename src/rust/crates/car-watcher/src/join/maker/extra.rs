//! A different writer changes only the transport of the home that saw it.
use super::*;

pub struct HomeTransport {
    transport: Arc<Transport>,
    default: String,
    alternate: Stamp,
    due: f64,
    wait: f64,
}

impl HomeTransport {
    pub fn new(transport: Arc<Transport>) -> Self {
        let default = held(&transport).codex_exe.clone();
        Self {
            transport,
            default,
            alternate: None,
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

    fn refresh(&mut self, now: f64) {
        // A worker keeps this inner Arc from preparation through the launch guard.
        if now < self.due || Arc::strong_count(&self.transport.0) != 1 {
            return;
        }
        let mut backend = held(&self.transport);
        if backend.named_engine {
            return;
        }
        // Only a separately selected build needs its own replacement check.
        if self.alternate.is_some() {
            self.due = now + ELSEWHERE_FIRST_WAIT;
            if file_stamp(&backend.codex_exe) != self.alternate {
                let next = at(&backend, &self.default);
                if next.codex_home != backend.codex_home || next.codex_exe != self.default {
                    return;
                }
                *backend = next;
                self.alternate = None;
                self.wait = ELSEWHERE_FIRST_WAIT;
                return;
            }
        }
        if !backend.home_writer_pending() {
            return;
        }
        self.due = now + self.wait;
        let config = car_config::Os::here(false, Arc::new(crate::app::Probe));
        if let Some(next) = backend.home_writer(&config) {
            self.alternate = if next.codex_exe == self.default {
                None
            } else {
                let Some(stamp) = file_stamp(&next.codex_exe) else {
                    return;
                };
                Some(stamp)
            };
            *backend = next;
            self.wait = ELSEWHERE_FIRST_WAIT;
        } else {
            self.wait = (self.wait * 2.0).min(ELSEWHERE_LONGEST_WAIT);
        }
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
