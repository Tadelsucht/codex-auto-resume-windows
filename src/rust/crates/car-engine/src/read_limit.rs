//! Page exhaustion is a retryable read failure confined to this conversation.
use crate::{
    Engine, Rec, UNSENT,
    py::{get, row, text_of},
};
use car_machine::pyval::Py;
use car_policy::classify::gates::{BLOCK, decode_gates, gate};

impl Engine {
    pub(crate) fn note_limit(&self, rec: &Rec, reason: &str) -> Py<()> {
        if !matches!(reason, "history_page_budget" | "queue_page_budget") {
            return Ok(());
        }
        let Some(current) = self.store.get(rec.key())? else {
            return Ok(());
        };
        // Never change a claim, a withdrawal or evidence for optional resend.
        if !crate::rec::state_of(&current).is_some_and(|s| UNSENT.contains(&s)) {
            return Ok(());
        }
        let now = self.now();
        let mut gates = decode_gates(get(&current, "gate_eval"));
        let message = gate(BLOCK, "projection_table_missing");
        if gates.get("engine_compatible") != Some(&message) {
            gates.set("engine_compatible", message);
            self.store.record_gates(rec.key(), &gates, now)?;
        }
        if text_of(&current, "last_error") != Some(reason) {
            self.store.update(
                rec.key(),
                &row(vec![("last_error", car_machine::json::Value::from(reason))]),
                Some(now),
                None,
                0,
            )?;
        }
        Ok(())
    }
}
