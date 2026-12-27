use super::*;
use car_policy::plug::{Alternative, Answer, Hook, Plug, Route, Unloaded};
use std::sync::atomic::AtomicU64;

struct Opening(bool, Arc<AtomicU64>, world::Clock);
impl Plug for Opening {
    fn unloaded(&self, _: &Value) -> Hook<Unloaded> {
        Ok(Answer::Is(if self.0 {
            Unloaded::Queued(Alternative::QueueForOpen)
        } else {
            Unloaded::Route(Box::new(Opening(false, self.1.clone(), self.2.clone())))
        }))
    }
}
impl Route for Opening {
    fn resume(
        &self,
        _: &str,
        still: Option<&dyn Fn() -> bool>,
        _: Option<&Str>,
        _: Option<&str>,
    ) -> Value {
        self.2.turn(31.);
        let ok = still.unwrap()();
        if ok {
            self.1.fetch_add(1, Ordering::SeqCst);
        }
        Value::Object(Map::from([(
            "outcome".into(),
            if ok { "unknown" } else { "not_started" }.into(),
        )]))
    }
}
#[test]
fn usage_is_dated_when_the_read_finishes() {
    let mut w = scratch("usage-finished");
    w.engine.backend = Box::new(Slow(w.sim.clone(), w.clock.clone()));
    w.engine.clear_usage_cache();
    w.engine.usage().unwrap();
    assert_eq!(w.engine.usage_cached().unwrap().0, w.clock.now());
}

fn slow_open(queued: bool) {
    let calls = Arc::new(AtomicU64::new(0));
    let mut w = World::new(&format!("slow-route-{queued}"), &|_, _, clock| {
        Arc::new(Guarded::new(Box::new(Opening(
            queued,
            calls.clone(),
            clock,
        ))))
    });
    let (thread, id) = due(&mut w, world::QUEUED);
    w.sim.unloaded.lock().unwrap().insert(thread);
    w.engine.backend = Box::new(Slow(w.sim.clone(), w.clock.clone()));
    let clock = w.clock.clone();
    w.engine.presend_problem_replaced = Some(Box::new(move |_, _| {
        clock.turn(31.);
        Ok(None)
    }));
    w.tick(130.);
    assert_eq!(
        calls.load(Ordering::SeqCst) + w.sim.sends.load(Ordering::SeqCst),
        1,
        "{:?}",
        w.store.get(&id).unwrap().unwrap()["state"]
    );
}

#[test]
fn queue_for_open_refreshes_after_a_slow_last_look() {
    slow_open(true)
}
#[test]
fn a_route_refreshes_both_before_and_after_opening() {
    slow_open(false)
}
