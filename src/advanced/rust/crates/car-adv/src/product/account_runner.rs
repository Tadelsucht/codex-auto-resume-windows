//! Adapt the report runner's windowless process to the account runner contract.
use car_machine::json::{Str, Value};
use car_platform::spawn::{Child, Spawn, SpawnError};

use crate::codex::account::{Ran, Runner};
use crate::codex::authfile::Fault;
use crate::report::github::{self, Call, FLAGS, Jobs, RunError, Runner as _, SystemJobs};

/// The product's runner: report/github's process runner (windowless, suspended, in the job), as account.switch hands
/// it its argv, environment and folder, with the engine's own start.
pub struct ProcessRunner;

/// The one job object, and every start in it an engine's: held only until it exists where another account could change it.
struct EngineJobs;
impl Jobs for EngineJobs {
    fn start(&self, spawn: &Spawn) -> Result<Child, SpawnError> {
        car_codex::pairing::start_engine_here(spawn, cfg!(test))
    }
    fn adopt(&self, child: &mut Child) -> std::io::Result<()> {
        SystemJobs.adopt(child)
    }
}

impl Runner for ProcessRunner {
    fn run(
        &self,
        argv: &[String],
        env: &[(String, String)],
        cwd: &str,
        timeout: f64,
    ) -> Result<Value, Ran> {
        let call = Call {
            argv: argv.to_vec(),
            env: env.to_vec(),
            cwd: cwd.to_owned(),
            stdin: None,
            timeout: timeout as u64,
            flags: FLAGS,
        };
        let runner = github::ProcessRunner {
            jobs: std::sync::Arc::new(EngineJobs),
        };
        match runner.run(&call) {
            Ok((code, out, err)) => Ok(Value::Array(vec![
                Value::from(code),
                Value::Str(Str::new(&out)),
                Value::Str(Str::new(&err)),
            ])),
            Err(RunError::Timeout) => Err(Ran::Timeout),
            Err(RunError::Refused(reason)) => {
                Err(Ran::Raised(Fault::new("ReportRefused", reason.as_str())))
            }
            Err(RunError::Failed(class)) => Err(Ran::Raised(Fault::new(class, "the run failed"))),
            Err(RunError::Raised(class)) => Err(Ran::Raised(Fault::new(&class, "the run raised"))),
        }
    }
}
