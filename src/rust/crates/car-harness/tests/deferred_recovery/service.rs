//! Real engine replacement and a due delivery at the next home.
use super::*;
use std::{sync::Mutex, time::Instant};

struct Slow {
    db: History,
    clock: world::Clock,
    seen: Mutex<Vec<(String, Instant)>>,
}
impl Tables for Slow {
    fn tables(&self, _: &'static Kind, _: &Scope) -> car_codex::Result<Connection> {
        panic!("missing home deadline")
    }
    fn tables_until(
        &self,
        kind: &'static Kind,
        scope: &Scope,
        until: Instant,
    ) -> car_codex::Result<Connection> {
        let mut seen = self.seen.lock().unwrap();
        let second = seen.len() % 2 == 1;
        if second {
            assert_eq!(seen.last().unwrap().1, until);
        }
        seen.push((scope.threads[0].clone(), until));
        self.clock.turn(if second { 1. } else { 19. });
        self.db.tables(kind, scope)
    }
}

#[test]
fn another_home_gets_its_turn_and_unfinished_observations_rotate() {
    let _guard = SWITCH.lock().unwrap_or_else(|p| p.into_inner());
    documented::set_on(true);
    let mut other = World::new("due-neighbor", &|_, _, _| Arc::new(Guarded::null()));
    let neighbor = other.new_conversation();
    other.codex(|db| db.fail_usage(&neighbor, BASE, BASE + 3600.));
    other.tick(1.);
    let mut w = World::new("slow-home", &|_, _, _| Arc::new(Guarded::null()));
    let mut ids = (0..4).map(|_| w.new_conversation()).collect::<Vec<_>>();
    ids.sort();
    let root = w.codex(|db| {
        for id in &ids {
            db.fail_usage(id, BASE, BASE + 3600.);
        }
        db.root.clone()
    });
    let history = Arc::new(Slow {
        db: History(root.clone(), AtomicUsize::new(0)),
        clock: w.clock.clone(),
        seen: Mutex::default(),
    });
    let clock = w.clock.clone();
    let bind = |breaks: &mut car_codex::source::BreakHistory| {
        let clock = clock.clone();
        LocalSource::new(Arc::new(PolicyOs), root.to_str().unwrap(), None)
            .unwrap()
            .with_documented(Some(history.clone()))
            .with_read_clock(Arc::new(move || clock.now()), 1000)
            .with_break_history(breaks)
    };
    let mut breaks = Default::default();
    let first = bind(&mut breaks);
    w.engine.source = Box::new(CodexSource(first.clone()));
    first.begin_documented_look(false);
    w.tick(1.);
    assert_eq!(w.store.all_records().unwrap().len(), 4);
    Connection::open(root.join("thread_history_2.sqlite"))
        .unwrap()
        .execute_batch("CREATE TABLE thread_turns(thread_id)")
        .unwrap();
    for by in [30., 30.] {
        w.clock.turn(by);
        first.begin_documented_look(false);
        w.tick(0.);
    }
    assert!(history.seen.lock().unwrap().is_empty());
    drop(first);
    let side = world::Side {
        base: root.parent().unwrap().into(),
        clock: w.clock.clone(),
        sim: w.sim.clone(),
        own: ids.clone(),
    };
    w.engine = side.engine(
        &w.store,
        Arc::new(Guarded::null()),
        Box::new(|_, _, _| {}),
        Box::new(|_, _| Ok(())),
    );
    let next = bind(&mut breaks);
    w.engine.source = Box::new(CodexSource(next.clone()));
    other.clock.turn(3700.);
    for by in [30., 60.] {
        w.clock.turn(by);
        next.begin_documented_look(false);
        let before = w.clock.now();
        w.tick(0.);
        let elapsed = w.clock.now() - before;
        assert_eq!(elapsed, 20.);
        other.tick(elapsed);
        assert_eq!(other.sim.sends.load(SeqCst), 1);
    }
    let seen = history.seen.lock().unwrap();
    assert_eq!(
        seen.iter().map(|p| &p.0).collect::<Vec<_>>(),
        ids.iter().collect::<Vec<_>>()
    );
    assert_eq!(w.sim.sends.load(SeqCst), 0);
    documented::set_on(false);
}
