use super::*;
pub fn for_thread(id: Value) -> Row {
    row(vec![
        (
            "interruption_id",
            Value::from("00000000000000000000000000000000000000000000000000000000000000a1"),
        ),
        ("thread_id", id),
        ("state", Value::from("waiting_retry")),
        ("category", Value::from("server_5xx")),
        ("marker", Value::from("[codex-auto-resume:00000000a1]")),
    ])
}

pub(super) struct Clock;
impl LocalClock for Clock {
    fn localtime(&self, _seconds: f64) -> Py<Tm> {
        panic!("unexpected localtime")
    }
    fn mktime(
        &self,
        _year: i64,
        _mon: i64,
        _mday: i64,
        _hour: i64,
        _min: i64,
        _sec: i64,
    ) -> Py<f64> {
        panic!("unexpected mktime")
    }
}
pub(super) struct Paths;
impl Os for Paths {
    fn is_symlink(&self, _path: &Path) -> bool {
        false
    }
    fn is_junction(&self, _path: &Path) -> bool {
        false
    }
    fn normcase(&self, text: &[u16]) -> Vec<u16> {
        text.to_vec()
    }
    fn abspath(&self, text: &[u16]) -> Vec<u16> {
        text.to_vec()
    }
    fn resolve(&self, text: &[u16]) -> Result<Vec<u16>, &'static str> {
        Ok(text.to_vec())
    }
}

impl car_scheduler::Source for World {
    fn marker_rows(&self, _: &str, _: &str) -> Py<Vec<Map>> {
        self.note("marker_rows");
        Ok(self.receipt.borrow().iter().cloned().collect())
    }
    fn queued_rows(&self, _: &str, _: &str) -> Py<Vec<Map>> {
        self.note("queued_rows");
        Ok(Default::default())
    }
    fn queue_row(&self, _: &str, queue: &str, _: &str) -> Py<Map> {
        self.note("queue_row");
        if self.stored_queue.as_deref() == Some(queue) {
            return Ok(row(vec![
                ("exists", Value::Bool(true)),
                ("has_marker", Value::Bool(true)),
            ]));
        }
        Ok(Default::default())
    }
    fn later_turns(&self, _: &str, _: &Value, _: &str) -> Py<Vec<Map>> {
        self.note("later_turns");
        Ok(self.receipt.borrow().iter().cloned().collect())
    }
    fn foreign_queued(&self, _: &str, _: &str) -> Py<i64> {
        self.note("foreign_queued");
        let saw = |name: &str| self.calls.borrow().iter().any(|s| s == name);
        if saw("send") {
            self.note("drained");
        }
        let opening = saw("opening") || saw("submission_guard");
        let arrived = opening && self.during_preflight == Some("channel_queue");
        Ok(i64::from(self.changed("queued") || arrived))
    }
}
