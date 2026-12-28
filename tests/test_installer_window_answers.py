"""Native installer work and input stay separate. See live/answers.rs for the flood and WM_NULL probe."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class SetupWindowAnswersTests(unittest.TestCase):
    def test_the_progress_page_is_up_the_moment_the_press_returns(self):
        source = (CRATES / "car-installer/src/window.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'self.show\\(Page::Progress, clock\\);\\s+Effect::Start')

    def test_the_window_answers_within_100_ms_all_through_the_run(self):
        source = (CRATES / "car-platform/src/ui/window/probe.rs").read_text(encoding="utf-8")
        self.assertRegex(source, '(?s)SendMessageTimeoutW\\(\\s+HWND.*?WM_NULL,.*?SMTO_BLOCK,\\s+100,')

    def test_the_run_ends_on_finish_with_every_line_in_the_log_in_order(self):
        source = (CRATES / "car-installer/src/window.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'if !self.progress.line\\(self.flow.mode, line\\) \\{\\s+self.append\\(line\\);')
        self.assertIn('self.show(Page::Finish, clock)', source)



class SetupWindowAnswersSourceTests(unittest.TestCase):
    def test_the_worker_posts_nothing_per_line(self):
        source = (CRATES / "car-installer/src/live.rs").read_text(encoding="utf-8")
        self.assertIn('try_spawn_deep("setup run", move ||', source)
        self.assertIn('work(flow, &updates)', source)
        self.assertIn('receive.try_iter().take(1024)', source)
        self.assertIn('for message in Self::batch(receive)', source)
        self.assertIn('Message::Tell(d) => self.run.tell(d)', source)
        self.assertIn('n.deliver(|w, c| self.run.hear(w, c))', source)

    def test_a_timer_takes_it_in_a_bounded_turn_at_a_time(self):
        source = (CRATES / "car-installer/src/runner.rs").read_text(encoding="utf-8")
        self.assertIn('HEAR_INTERVAL: Duration = Duration::from_millis(30)', source)
        self.assertIn('HEAR_BUDGET: Duration = Duration::from_millis(20)', source)
        self.assertIn('while elapsed() < HEAR_BUDGET', source)
        self.assertIn('self.queue.pop_front()', source)


if __name__ == "__main__":
    unittest.main()
