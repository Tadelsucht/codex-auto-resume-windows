use super::*;

fn handed_over(runtime: &Runtime, age: i64) {
    save(runtime);
    assert_eq!(runtime.records(&On).unwrap().len(), 1);
    runtime
        .state
        .writing(|db| {
            db.execute_batch(&format!(
                "UPDATE records SET state='in_flight', claims=1, claimed_at=unixepoch()-{age};
             UPDATE prompts SET launching_at=unixepoch()-{age}, sent_at=unixepoch()-{age},
                 trigger='recurring', every='day', occurrences=3;"
            ))
            .unwrap();
            Ok(())
        })
        .unwrap();
}

fn cancel(runtime: &Runtime) -> Value {
    let answer = ask(
        runtime,
        "advanced-prompt-cancel",
        fields([("prompt", 1.into()), ("generation", generation(runtime))]),
    );
    done(&answer);
    field(&answer, "cancelled")
}

fn ended(runtime: &Runtime) {
    let row = runtime.state.prompt(&1.into()).unwrap().unwrap();
    assert_eq!(row["state"], text("done"));
    assert_eq!(row["reason"], text("unknown"));
    assert_eq!(row["words"], Value::Null);
    assert_eq!(row["sent_count"], 1.into());
    assert_eq!(row["record_state"], text("finished"));
    assert_eq!(row["withdraw"], Value::Bool(false));
    drive(runtime, "First");
    assert!(runtime.records(&On).unwrap().is_empty());
    assert_eq!(runtime.state.prompt(&1.into()).unwrap().unwrap(), row);
    inuse::forget(&runtime.paths.home);
}

#[test]
fn a_driven_home_still_watches_and_withdraws_after_a_day() {
    scratch("flight-local", &["prompt_queue"], |runtime| {
        handed_over(runtime, 86401);
        assert_eq!(runtime.records(&Paused).unwrap().len(), 1);
        assert_eq!(cancel(runtime), text("withdrawing"));
        let watch = runtime.records(&Paused).unwrap();
        assert_eq!(field(&watch[0], "withdraw"), Value::Bool(true));
        inuse::forget(&runtime.paths.home);
    });
}

#[test]
fn an_absent_home_ends_unproven_after_a_day_even_while_paused() {
    scratch("flight-aged", &["prompt_queue"], |runtime| {
        handed_over(runtime, 86000);
        drive(runtime, "Second");
        let before = runtime.state.prompt(&1.into()).unwrap();
        assert!(runtime.records(&Paused).unwrap().is_empty());
        assert_eq!(runtime.state.prompt(&1.into()).unwrap(), before);
        runtime
            .state
            .writing(|db| {
                db.execute_batch(
                    "UPDATE prompts SET sent_at=unixepoch()-86400, launching_at=unixepoch()-86400",
                )
                .unwrap();
                Ok(())
            })
            .unwrap();
        assert!(runtime.records(&Paused).unwrap().is_empty());
        ended(runtime);
    });
}

#[test]
fn cancel_ends_a_foreign_hand_over_at_once() {
    scratch("flight-cancel", &["prompt_queue"], |runtime| {
        handed_over(runtime, 30);
        drive(runtime, "Second");
        assert_eq!(cancel(runtime), text("cancelled"));
        ended(runtime);
    });
}
