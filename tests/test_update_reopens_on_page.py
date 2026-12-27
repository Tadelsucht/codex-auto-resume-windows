"""The two Dashboard install routes must forward the same page to either opener.

bootstrap/tests.rs exercises the environment of both plans, dashboard.rs
the launched command, and car-bin/tests/setup_link_programs.rs the setup
handoff. Keep the connections from the two live callers under test here.
"""
from pathlib import Path
import re
import unittest


CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"


def source(name: str, crate: str = "car-window") -> str:
    return re.sub(r"\s+", " ", (CRATES / crate / "src" / (name + ".rs")).read_text(encoding="utf-8"))


class UpdateReopensOnPageTests(unittest.TestCase):
    def test_the_page_word_is_the_one_the_window_s_own_reopen_writes(self):
        bootstrap = source("bootstrap")
        self.assertIn("crate::reopen::page(&d.page) || d.extra_pages.contains(&d.page.as_str())", bootstrap)
        self.assertIn('out.push(format!("--page={p}"))', source("reopen"))
        self.assertIn('args.extend(page.map(|page| format!("--page={page}")))', source("dashboard", "car-installer"))
        setup = source("lib", "car-bin")
        self.assertIn('then(|| format!("--page={value}"))', setup)
        self.assertIn("page = page_word(&value.to_string_lossy())", setup)
        self.assertIn("argv.extend(page)", setup)

    def test_the_new_dashboard_this_window_opens_is_started_on_the_page(self):
        update = source("maintenance")
        self.assertIn("let page = bootstrap::page(w.data)", update)
        self.assertIn("dashboard && self.opened(page.as_deref())", update)
        self.assertIn("car_installer::dashboard::open(&root, page)", update)
        self.assertIn("ended.dashboard && self.runner.open_dashboard(page(d).as_deref())", source("versions"))
        dashboard = source("dashboard", "car-installer")
        self.assertIn("there && (hand() || starting() || launch())", dashboard)
        self.assertIn("let Some(start) = start(home, page)", dashboard)
        self.assertIn("launch(&start).inspect(|pid| grant(*pid))", dashboard)

    def test_the_setup_program_is_told_the_page_through_the_bootstrap_s_environment(self):
        self.assertIn("Request::update(&version, preview, bootstrap::page(w.data))", source("maintenance"))
        self.assertIn("page: page(d)", source("versions"))
        bootstrap = source("bootstrap")
        self.assertIn("Start::new(root, request.flags.clone(), request.page.clone())", bootstrap)
        for code in [bootstrap, source("start", "car-installer")]:
            self.assertIn("PAGE,", code)
            self.assertIn("eq_ignore_ascii_case", code)
            self.assertIn("env.push((PAGE.into(), page.into()))", code)

    def test_the_window_and_the_setup_program_name_the_same_variable(self):
        for crate, file, name in [("car-installer", "start", "PAGE"), ("car-bin", "lib", "UPDATING_PAGE")]:
            self.assertIn(f'pub const {name}: &str = "CODEX_AUTO_RESUME_UPDATING_PAGE";', source(file, crate))


if __name__ == "__main__":
    unittest.main()
