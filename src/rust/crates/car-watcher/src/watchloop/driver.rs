//! One engine per home. A replacement starts with empty caches, but
//! must retry any proven non-launch against the original reservation.
use super::{Map, Res, Value};

pub trait TickEngine: crate::waking::Sleeper + crate::afterwork::Activity {
    fn exchange_refunds(&mut self, _held: &mut car_engine::announce::Refunds) {}
    fn tick(&mut self) -> Res<()>;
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
