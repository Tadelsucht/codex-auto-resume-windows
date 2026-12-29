//! One engine per home. A replacement starts with empty caches, but
//! must retry any proven non-launch against the original reservation.
use super::{Map, Res, Value};

pub trait TickEngine: crate::waking::Sleeper + crate::afterwork::Activity {
    fn exchange_refunds(&mut self, _held: &mut car_engine::announce::Refunds) {}
    fn tick(&mut self) -> Res<()>;
    /// The next full look and the queue interval for a home using documented reads.
    fn documented_wait(&self) -> Option<(Option<f64>, f64)> {
        None
    }
    fn watch_needed(&mut self) -> Res<bool>;
    fn watch(&mut self) -> Res<()>;
    /// Reconcile one claim, or the outgoing plug's watch-only batch for None.
    fn handover(&mut self, _row: Option<&Map>, _until: std::time::Instant) -> bool {
        false
    }
    /// `engine.last_usage()`: (when, windows) of the last reading, or None.
    fn last_usage(&mut self) -> Res<Option<(Value, Value)>>;
    fn detection_failed(&self) -> Option<bool>;
    fn handed_waits(&self) -> Map;
    fn version_seen(&self) -> Value {
        Value::Null
    }
    fn reset_grace(&self) -> f64 {
        0.
    }

    fn apply_policy(&mut self, values: &Value, managed: &car_policy::settings::managed::Managed);
    fn set_retiring(&mut self, retiring: bool);
    fn set_removal_pending(&mut self, _pending: bool) {}
    fn latest_failures(&mut self, since: f64) -> Res<Vec<Value>>;
    fn passed_over(&mut self, _since: f64) -> Res<Vec<Value>> {
        Ok(Vec::new())
    }
    /// The soak probe's look (feature `soak-probe`): each long-lived collection's size, by name.
    #[cfg(feature = "soak-probe")]
    fn probe_sizes(&self) -> Vec<(&'static str, usize)> {
        Vec::new()
    }
}

pub(crate) fn replace(old: &mut Box<dyn TickEngine>, mut new: Box<dyn TickEngine>) {
    let mut held = Default::default();
    old.exchange_refunds(&mut held);
    new.exchange_refunds(&mut held);
    *old = new;
}

impl super::Loop {
    pub(super) fn stop_refunds(
        &mut self,
        engine: &mut Option<Box<dyn TickEngine>>,
        store: &std::rc::Rc<car_store::Store>,
    ) {
        store.try_at_stop(|| {
            let _ = super::guarded(|| {
                let writer = crate::join::store::EngineStore(store.clone(), None);
                self.flush_refunds(engine.as_mut(), &writer);
                Ok(())
            });
        });
    }

    /// All homes use the same store and share one deadline, including
    /// the default home's proof parked here during a failed rebuild.
    pub fn flush_refunds(
        &mut self,
        engine: Option<&mut Box<dyn TickEngine>>,
        store: &dyn car_engine::seam::Store,
    ) {
        let until = std::time::Instant::now() + std::time::Duration::from_secs(1);
        self.refunds.flush(store, until, crate::clock::wall);
        for engine in engine
            .into_iter()
            .chain(self.homes.runs.iter_mut().map(|run| &mut run.engine))
        {
            let mut held = Default::default();
            engine.exchange_refunds(&mut held);
            held.flush(store, until, crate::clock::wall);
        }
    }

    pub(super) fn rebuild(
        &mut self,
        world: &mut dyn super::World,
        store: &std::rc::Rc<car_store::Store>,
        engine: &mut Option<Box<dyn TickEngine>>,
    ) -> Res<()> {
        // Keep the receipts even if construction fails for several ticks.
        if let Some(mut old) = engine.take() {
            old.exchange_refunds(&mut self.refunds);
        }
        let mut built = self.build(std::time::Instant::now, || {
            let built = super::guarded(|| world.engine(store));
            world.compatibility_tick();
            built
        })?;
        built.exchange_refunds(&mut self.refunds);
        *engine = Some(built);
        Ok(())
    }
    fn build<T>(
        &mut self,
        clock: impl Fn() -> std::time::Instant,
        make: impl FnOnce() -> Res<T>,
    ) -> Res<T> {
        use crate::join::maker::{ELSEWHERE_FIRST_WAIT, ELSEWHERE_LONGEST_WAIT};
        if self.build_retry.is_some_and(|(due, _)| clock() < due) {
            return Err(super::Fault::named("Unreadable", ""));
        }
        let result = make();
        self.build_retry = result.is_err().then(|| {
            let wait = self.build_retry.map_or(ELSEWHERE_FIRST_WAIT, |(_, last)| {
                (last * 2.).min(ELSEWHERE_LONGEST_WAIT)
            });
            (clock() + std::time::Duration::from_secs_f64(wait), wait)
        });
        result
    }
}

#[test]
fn failed_construction_backs_off_until_a_success() {
    let mut state = super::Loop::new();
    let start = std::time::Instant::now();
    let mut calls = Vec::new();
    for t in (0..=1810).step_by(5) {
        let _ = state.build(
            || start + std::time::Duration::from_secs(t),
            || {
                calls.push(t);
                if t == 1800 {
                    Ok(())
                } else {
                    Err(super::Fault::named("AdapterError", "missing"))
                }
            },
        );
    }
    assert_eq!(calls, [0, 60, 180, 420, 900, 1800, 1805]);
}
