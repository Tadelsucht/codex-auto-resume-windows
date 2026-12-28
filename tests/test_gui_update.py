"""Bootstrap version vectors and window actions paired with the native reply tests."""

import json
import re
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"
WINDOW = CRATES / "car-window/src"


def source(name):
    return (WINDOW / name).read_text(encoding="utf-8")


# The `prerelease:` line alone, as PrereleaseLine reads it: what the window would put on the
# bootstrap's command line after a yes, or None. Every version of the version rule's table is
# added below, as `prerelease: v<version>`; these are the ways the line itself can be wrong.
PRERELEASE_LINES = {
    "prerelease: v0.6.12-alpha": "0.6.12-alpha",
    "  prerelease: v0.6.12-beta.2  ": "0.6.12-beta.2",
    "prerelease: 0.6.12-alpha": None,                       # no v
    "prerelease: V0.6.12-alpha": None,
    "prerelease: v0.6.12": None,                            # a release is not a pre-release
    "prerelease: v0.06.12-alpha": None,                     # a leading zero names another tag
    "prerelease: v00.6.12-alpha": None,
    "prerelease: v0.6.12-alpha -Force": None,               # nothing more on the command line
    "prerelease: v0.6.12-alpha;calc": None,
    "prerelease: v0.6.12-alpha\"": None,
    "prerelease: v1234567.0.0-alpha": None,
    "prerelease:v0.6.12-alpha": None,
    "prerelease: ": None,
    "update: current 0.6.0": None,
    # The last line counts, as the `update:` line's does.
    "prerelease: v0.6.12-alpha\nprerelease: nonsense": None,
    "prerelease: nonsense\nprerelease: v0.6.12-beta": "0.6.12-beta",
}

def prerelease_lines() -> dict:
    """PRERELEASE_LINES, and every version of the version rule's table as a `prerelease:` line:
    the window takes exactly the rule's pre-releases, as the bootstrap does."""
    import test_version_rule
    rule = {version for version, accepted in test_version_rule.CASES if accepted and "-" in version}
    lines = dict(PRERELEASE_LINES)
    for version, _ in test_version_rule.CASES:
        if "\n" in version or "\r" in version:
            continue                    # a line break ends the line; the cases above cover that
        # The window trims the line it reads, as it does the `update:` line, so what follows the
        # `v` is the version when the trimmed line's version is one by the rule.
        text = "prerelease: v" + version
        said = text.strip()[len("prerelease: v"):]
        lines[text] = said if said in rule else None
    return lines


class ButtonTests(unittest.TestCase):
    def test_the_native_table_contains_every_version_rule_case(self):
        cases = source("maintenance/update_tests.rs").split("fn only_an_exact_preview_tag_can_be_offered()", 1)[1]
        cases = cases.split("] {", 1)[0]
        for text, version in prerelease_lines().items():
            with self.subTest(text=text):
                word = "None" if version is None else f"Some({json.dumps(version)})"
                self.assertRegex(cases, r"\(\s*" + re.escape(json.dumps(text, ensure_ascii=False))
                                 + r",\s*" + re.escape(word) + r",?\s*\)")

    def test_a_check_requires_a_press_and_permission(self):
        page = source("diagnostics.rs")
        self.assertIn('"action.check_updates",', page)
        self.assertRegex(page, r'!busy\s*&& match key \{\s*"action.check_updates" \| "action.pick_version" => !d.busy.managed')
        data = source("data.rs")
        self.assertIn('keys.contains(&Value::from("DisableUpdateCheck"))', data)
        self.assertIn('!self.waiting() && !self.managed', data)
        actions = source("maintenance.rs")
        self.assertEqual(actions.count("self.begin(Job::Check"), 1)
        self.assertRegex(actions, r'Message::Press\("action.check_updates"\) if w.data.busy.update\(\) => \{\s*self.begin\(Job::Check')
        self.assertIn('Event::Checked(Update::of(bootstrap::run(&root, &Request::check(), None)))',
                      source("maintenance/worker.rs"))
        self.assertIn("diag.update_managed", source("diagnostics/health.rs"))

    def test_preview_needs_a_yes_and_the_exact_offer(self):
        actions = source("maintenance.rs")
        self.assertLess(actions.index('result.outcome == "available"'), actions.index('&& let Some(v) = &result.preview'))
        self.assertIn('matches!(result.outcome, "current" | "newer-local")', actions)
        self.assertEqual(actions.count('self.ask("preview"'), 1)
        self.assertIn('w.field("confirm.prerelease", "version", v)', actions)
        dialog = source("maintenance/dialogs.rs")
        self.assertIn('"preview" => ("action.install_prerelease", "action.not_now", Weight::Plain)', dialog)
        self.assertIn("start_on_cancel: true", dialog)
        install = actions.split('let preview = key == "preview";', 1)[1]
        self.assertLess(install.index("if !yes"), install.index("let Some(v) = offer.preview"))
        self.assertIn("Request::update(&version, preview,", install)
        self.assertEqual(source("bootstrap.rs").count('"-Version"'), 1)
        self.assertIn('vec!["-Version".into(), version.into()]', source("bootstrap.rs"))

    def test_the_shared_bootstrap_plan_uses_system_powershell(self):
        script = source("bootstrap.rs")
        self.assertIn("pwsh::executable().filter(|_| script(root).is_file())", script)
        self.assertIn("plan(&shell, root, request,", script)
        self.assertIn("env.push((HOME.into(), root.into()))", script)
        shell = (CRATES / "car-platform/src/pwsh.rs").read_text(encoding="utf-8")
        self.assertIn('std::env::var("SystemRoot")', shell)
        self.assertIn("let path = under(root)", shell)
        self.assertIn('.join("System32").join("WindowsPowerShell").join("v1.0").join("powershell.exe")',
                      "".join(shell.split()))
