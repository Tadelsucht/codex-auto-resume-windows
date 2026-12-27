//! The live power port checks again at the Windows call. The final toast can take seconds.
use super::*;

pub(crate) struct AtRequest<P, F>(pub P, pub F);
impl<P: Powerdown, F: Fn() -> bool> Powerdown for AtRequest<P, F> {
    fn available(&self, action: &Value) -> Res<(bool, Option<String>)> {
        self.0.available(action)
    }
    fn other_sessions(&self) -> Res<Value> {
        self.0.other_sessions()
    }
    fn idle_seconds(&self) -> Res<Value> {
        self.0.idle_seconds()
    }
    fn last_error(&self) -> Res<Value> {
        self.0.last_error()
    }

    fn act(&self, action: &Value) -> Res<Value> {
        if (self.1)() {
            return Ok(Value::Null);
        }
        let others = if pyval::is(action, "shut_down") {
            self.other_sessions()?
        } else {
            0.into()
        };
        if let Some(reason) = decision::judge_presence(action, &others, &self.idle_seconds()?) {
            return Ok(reason.into());
        }
        if (self.1)() {
            return Ok(Value::Null);
        }
        self.0.act(action)
    }
}

impl PowerControl for car_control::Control {
    fn read_power_action(&self, now: f64) -> Res<(String, Value)> {
        let (why, document) = self.read_power_action_at(now)?;
        Ok((why.to_owned(), document))
    }
    fn power_batch_end(&self, nonce: &Value, result: &str, now: f64) -> Res<bool> {
        Ok(car_control::Control::power_batch_end(
            self,
            nonce,
            &Value::from(result),
            Some(now),
        ))
    }
    fn power_batch_finish(&self, nonce: &Value, now: f64) -> Res<Option<String>> {
        Ok(car_control::Control::power_batch_finish(self, nonce, Some(now)).map(str::to_owned))
    }
    fn power_withheld(&self, finished: f64, by_person: bool, now: f64) -> Res<bool> {
        Ok(car_control::Control::power_withheld(
            self, finished, by_person, now,
        ))
    }
    fn power_refused(&self, now: f64) -> Res<bool> {
        Ok(car_control::Control::power_refused(self, Some(now)))
    }
    fn power_show(&self, nonce: &Value, shown: &Value) -> Res<bool> {
        Ok(car_control::Control::power_show(self, nonce, shown, None))
    }
    fn plug_power(&self, facts: &Value) -> Res<Option<Value>> {
        Ok(self.plug().power(facts))
    }
}
