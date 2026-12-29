//! Keep the runtime, the saved row and the conversation ID across a change of home.
use super::*;
use car_adv_codex::codex::inuse;

struct On;
impl car_policy::plug::View for On {
    fn thread_enabled(&self, _: &str) -> Result<bool, car_policy::plug::ReadFailed> {
        Ok(true)
    }
}

fn drive(runtime: &Runtime, name: &str) {
    let os = car_config::Os::here(false, Arc::new(car_control::host::Probe));
    let root = PathBuf::from(&runtime.paths.home);
    let folder = root.join(name);
    std::fs::create_dir_all(&folder).unwrap();
    inuse::tell(
        &runtime.paths.home,
        &root.join("no-codex.exe").to_string_lossy(),
        &folder.to_string_lossy(),
        &os,
    )
    .unwrap();
}

fn save(runtime: &Runtime) {
    drive(runtime, "First");
    done(&ask(
        runtime,
        "advanced-prompt-add",
        fields([
            ("thread_id", text(THREAD)),
            ("words", text("for first only")),
            ("trigger", text("after_turn")),
            ("generation", generation(runtime)),
        ]),
    ));
}

#[test]
fn a_copy_in_another_home_cannot_take_the_message() {
    scratch("saved-home", &["prompt_queue"], |runtime| {
        save(runtime);
        drive(runtime, "Second");
        assert!(runtime.records(&On).unwrap().is_empty());
        drive(runtime, "First");
        assert_eq!(runtime.records(&On).unwrap().len(), 1);
        drive(runtime, "Second");
        assert!(runtime.records(&On).unwrap().is_empty());
        inuse::forget(&runtime.paths.home);
    });
}

#[test]
fn a_waiting_message_says_which_check_stopped_it() {
    scratch("saved-why", &["prompt_queue"], |runtime| {
        save(runtime);
        drive(runtime, "Second");
        let list = ask(runtime, "advanced-prompts", Map::new());
        let Value::Array(ref rows) = field(&list, "prompts") else {
            panic!("{list:?}")
        };
        assert_eq!(field(&rows[0], "gate_reason"), text("other_home"));
        assert_eq!(field(&rows[0], "state"), text("waiting"));
        inuse::forget(&runtime.paths.home);
    });
}

#[test]
fn a_legacy_row_without_a_home_still_goes() {
    scratch("saved-legacy", &["prompt_queue"], |runtime| {
        runtime
            .state
            .add_prompt(
                &text(THREAD),
                &text("legacy"),
                &text("after_turn"),
                &Default::default(),
            )
            .unwrap();
        drive(runtime, "Second");
        assert_eq!(runtime.records(&On).unwrap().len(), 1);
        inuse::forget(&runtime.paths.home);
    });
}
