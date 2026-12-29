//! Only the four reads. Keep the initialized helper between calls, never a backend borrow.
use super::*;
use crate::{documented, pairing};

pub const READ_METHODS: [&str; 4] = [
    "thread/read",
    "thread/turns/list",
    "thread/items/list",
    "thread/queue/list",
];

// Unlike the finite helper, never salvage the ends of a long line (or log its method),
// replace a bad byte, or take an EOF as a newline. Bound bytes before JSON decoding.
pub(super) fn stream(input: impl Read) -> impl Read {
    Lines {
        source: BufReader::new(input),
        pending: std::io::Cursor::default(),
    }
}

struct Lines<R> {
    source: BufReader<R>,
    pending: std::io::Cursor<Vec<u8>>,
}

impl<R: Read> Read for Lines<R> {
    fn read(&mut self, out: &mut [u8]) -> std::io::Result<usize> {
        if self.pending.position() as usize == self.pending.get_ref().len() {
            let mut line = Vec::new();
            self.source
                .by_ref()
                .take(LINE_LIMIT as u64 + 1)
                .read_until(b'\n', &mut line)?;
            if line.is_empty() {
                return Ok(0);
            }
            if line.len() > LINE_LIMIT
                || !line.ends_with(b"\n")
                || line.strip_suffix(b"\r\n").unwrap_or(&line).contains(&b'\r')
                || std::str::from_utf8(&line).is_err()
            {
                return Err(std::io::ErrorKind::InvalidData.into());
            }
            self.pending = std::io::Cursor::new(line);
        }
        let read = self.pending.read(out)?;
        if self.pending.position() as usize == self.pending.get_ref().len() {
            self.pending = std::io::Cursor::default();
        }
        Ok(read)
    }
}

#[derive(Default)]
pub(super) struct Own(Option<(Value, Value)>);

impl Own {
    pub(super) fn mark(&mut self, system: &dyn crate::system::System, pid: u32) -> Result<()> {
        self.0 = pairing::own_server(system, &Value::from(i64::from(pid)))?;
        self.0.as_ref().map(|_| ()).ok_or_else(Error::unavailable)
    }
}

impl Drop for Own {
    fn drop(&mut self) {
        if let Some(mark) = &self.0 {
            pairing::own_server_gone(mark);
        }
    }
}

pub(crate) struct ReadHelper {
    // Declaration order matters. Reap the child before releasing its identity.
    helper: Helper,
    _own: Own,
}

impl ReadHelper {
    pub(crate) fn open(backend: &mut Backend) -> Result<Self> {
        if !documented::on() {
            return Err(Error::unavailable());
        }
        let mut own = Own::default();
        let session = Protocol::open_inner(backend, Some(&mut own))?;
        Ok(Self {
            helper: Helper::take(session),
            _own: own,
        })
    }

    pub(crate) fn call(&mut self, method: &str, params: Value) -> Result<Value> {
        if !documented::on() {
            return Err(Error::unavailable());
        }
        let helper = &mut self.helper;
        let deadline = Instant::now() + Duration::from_secs_f64(CALL_SECONDS);
        helper.sequence = helper
            .sequence
            .checked_add(1)
            .ok_or_else(Error::unavailable)?;
        send(&helper.input, helper.sequence, method, params, deadline)?;
        answer(
            helper.answers.as_ref().ok_or_else(Error::unavailable)?,
            helper.sequence,
            deadline,
        )
    }
}

fn send(
    input: &Input,
    sequence: i64,
    method: &str,
    params: Value,
    deadline: Instant,
) -> Result<()> {
    if !READ_METHODS.contains(&method) {
        return Err(Error::Adapter("protocol_method_not_allowed"));
    }
    let message = object(vec![
        ("id", Value::from(sequence)),
        ("method", Value::from(method)),
        ("params", params),
    ]);
    input.asks(sequence);
    input.write_line(&message, Some(deadline))
}

fn answer(answers: &Receiver<Map>, sequence: i64, deadline: Instant) -> Result<Value> {
    let id = Value::from(sequence);
    let reply = answers
        .recv_timeout(deadline.saturating_duration_since(Instant::now()))
        .map_err(|_| Error::unavailable())?;
    if Instant::now() >= deadline || reply.get("id") != Some(&id) || reply.contains_key(OVERSIZE) {
        return Err(Error::unavailable());
    }
    match wire::RpcAnswer(reply).result() {
        Ok(value) if matches!(&value,Value::Object(result) if !result.contains_key(OVERSIZE)) => {
            Ok(value)
        }
        _ => Err(Error::unavailable()),
    }
}

#[cfg(test)]
#[path = "../../tests/nu12/wire.rs"]
mod tests;
