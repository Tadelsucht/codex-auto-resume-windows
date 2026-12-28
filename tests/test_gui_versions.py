"""The native version dialog reads complete answers and uses the installer for network work."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CRATES = ROOT / "src/rust/crates"
WINDOW = CRATES / "car-window/src"
ENGLISH = ROOT / "src" / "codex_auto_resume" / "locales" / "en.json"

LISTED = "versions: listed 0.6.12-beta standard 0.6.13 v0.6.2 v0.6.11-alpha"
ROWS = [
    "version: 0.6.13 standard offered newer,release,kept,latest",
    "version: 0.6.13 advanced offered newer,release,kept,latest,edition",
    "version: 0.6.12-beta.2 standard refused not-offered",
    "version: 0.6.12-beta standard installed -",
    "version: 0.6.12-beta advanced offered same,prerelease,kept,edition",
    "version: 0.6.11 standard offered older,release,kept",
    "version: 0.6.11-alpha advanced offered older,prerelease,convert3,edition,advanced-off",
    "version: 0.6.10 standard offered older,release,convert3",
    "version: 0.6.6-alpha standard refused no-archive",
    "version: 0.6.5 standard refused no-checksum",
    "version: 0.6.4 standard refused managed-policy",
    "version: 0.6.3 advanced refused edition-first",
    "version: 0.6.3 standard refused older-prerelease",
]
GOOD = "\n".join(["  Asking api.github.com for this repository's whole list of releases, page by page."] + ROWS + [LISTED])


def rows_with(*replaced: str) -> str:
    """GOOD with its first row replaced by each of `replaced`."""
    return "\n".join(list(replaced) + ROWS[1:] + [LISTED])


# name -> (what -Versions prints, its exit code, the state read, the rows read, the listed line read)
VERSIONS = {
    "listed": (GOOD, 0, "listed", [row[len("version: "):] for row in ROWS],
               "0.6.12-beta standard 0.6.13 0.6.2 0.6.11-alpha"),
    "no_rows": ("versions: listed 0.6.12 advanced - v0.6.2 v0.6.11-alpha", 0, "listed", [],
                "0.6.12 advanced - 0.6.2 0.6.11-alpha"),
    "unavailable": ("  [!] The list of releases could not be read (timeout).\nversions: unavailable", 12,
                    "unavailable", [], None),
    # The line and the code have to agree, and "could not ask" carries no row.
    "unavailable_but_zero": ("versions: unavailable", 0, "unreadable", [], None),
    "unavailable_with_a_row": (ROWS[0] + "\nversions: unavailable", 12, "unreadable", [], None),
    "listed_but_twelve": (GOOD, 12, "unreadable", [], None),
    "listed_but_one": (GOOD, 1, "unreadable", [], None),
    "silent": ("", 0, "unreadable", [], None),
    "no_last_line": ("\n".join(ROWS), 0, "unreadable", [], None),
    "two_last_lines": (GOOD + "\n" + LISTED, 0, "unreadable", [], None),
    "a_row_after_the_last_line": (GOOD + "\n" + ROWS[0], 0, "unreadable", [], None),
    "an_unknown_last_line": ("\n".join(ROWS + ["versions: fine"]), 0, "unreadable", [], None),
    # A word outside the closed sets refuses the whole answer, never the row alone.
    "unknown_word": (rows_with("version: 0.6.13 standard offered newer,release,kept,shiny"), 0, "unreadable", [], None),
    "unknown_reason": (rows_with("version: 0.6.13 standard refused tired"), 0, "unreadable", [], None),
    "unknown_answer": (rows_with("version: 0.6.13 standard maybe -"), 0, "unreadable", [], None),
    "no_words": (rows_with("version: 0.6.13 standard offered "), 0, "unreadable", [], None),
    "a_fifth_field": (rows_with("version: 0.6.13 standard offered newer,release,kept -Force"), 0, "unreadable", [], None),
    "a_leading_zero": (rows_with("version: 0.6.013 standard offered newer,release,kept"), 0, "unreadable", [], None),
    "a_command_in_the_version": (rows_with("version: 0.6.13;calc standard offered newer,release,kept"), 0,
                                 "unreadable", [], None),
    "an_edition_in_capitals": (rows_with("version: 0.6.13 Standard offered newer,release,kept"), 0,
                               "unreadable", [], None),
    "two_orders": (rows_with("version: 0.6.13 standard offered newer,older,release,kept"), 0, "unreadable", [], None),
    "no_schema_word": (rows_with("version: 0.6.13 standard offered newer,release"), 0, "unreadable", [], None),
    "a_word_twice": (rows_with("version: 0.6.13 standard offered newer,release,kept,kept"), 0, "unreadable", [], None),
    # The words agree with the row they are on.
    "prerelease_word_on_a_release": (rows_with("version: 0.6.13 standard offered newer,prerelease,kept"), 0,
                                     "unreadable", [], None),
    "release_word_on_a_prerelease": (rows_with("version: 0.6.13-beta standard offered newer,release,kept"), 0,
                                     "unreadable", [], None),
    "latest_on_a_prerelease": (rows_with("version: 0.6.13-beta standard offered newer,prerelease,kept,latest"), 0,
                               "unreadable", [], None),
    "the_other_edition_without_its_word": (rows_with("version: 0.6.13 advanced offered newer,release,kept"), 0,
                                           "unreadable", [], None),
    "this_edition_with_the_word": (rows_with("version: 0.6.13 standard offered newer,release,kept,edition"), 0,
                                   "unreadable", [], None),
    "same_in_this_edition": (rows_with("version: 0.6.13 standard offered same,release,kept"), 0, "unreadable", [], None),
    "advanced_off_in_standard": (rows_with("version: 0.6.13 standard offered newer,release,kept,advanced-off"), 0,
                                 "unreadable", [], None),
    "installed_is_another_version": (rows_with("version: 0.6.13 standard installed -"), 0, "unreadable", [], None),
    "installed_with_words": (rows_with("version: 0.6.12-beta standard installed newer"), 0, "unreadable", [], None),
    "a_row_twice": (rows_with(ROWS[1]), 0, "unreadable", [], None),
    "the_floor_without_its_v": ("\n".join(ROWS + ["versions: listed 0.6.12-beta standard 0.6.13 0.6.2 v0.6.11-alpha"]),
                                0, "unreadable", [], None),
    "a_newest_that_is_no_version": ("\n".join(ROWS + ["versions: listed 0.6.12-beta standard latest v0.6.2 v0.6.11-alpha"]),
                                    0, "unreadable", [], None),
}

CONVERTED = "pick: state converted 12 1 2 3 1"
# name -> (what -Pick prints, its exit code, the outcome, the reason, the counts, the installed line)
PICKS = {
    "installed": ("pick: offered newer,release,kept,latest\n  Installing\n  [ok] done\npick: installed 0.6.13 standard", 0,
                  "installed", None, None, "0.6.13 standard"),
    "installed_after_the_conversion": ("pick: offered older,release,convert3\n" + CONVERTED +
                                       "\npick: installed 0.6.10 standard", 0,
                                       "installed", None, [12, 1, 2, 3, 1], "0.6.10 standard"),
    "installed_but_not_zero": ("pick: offered newer,release,kept\npick: installed 0.6.13 standard", 1,
                               "failed", None, None, None),
    "installed_without_its_offer": ("pick: installed 0.6.13 standard", 0, "failed", None, None, None),
    "installed_a_version_that_is_none": ("pick: offered newer,release,kept\npick: installed 0.6.13x standard", 0,
                                         "failed", None, None, None),
    # The installer's own failure: its code and no installed line. The conversion before it is still said.
    "the_installer_failed": ("pick: offered older,release,convert3\n" + CONVERTED + "\n  [!] Codex is not installed", 1,
                             "failed", None, [12, 1, 2, 3, 1], None),
    "unavailable": ("  [!] The list of releases could not be read.\npick: unavailable", 12, "unavailable", None, None, None),
    "unavailable_but_zero": ("pick: unavailable", 0, "failed", None, None, None),
    "refused_but_one": ("pick: refused busy", 1, "failed", None, None, None),
    "refused_for_no_known_reason": ("pick: refused tired", 15, "failed", None, None, None),
    "an_unknown_line": ("pick: offered newer,release,kept\npick: maybe", 0, "failed", None, None, None),
    "an_unknown_offered_word": ("pick: offered newer,shiny\npick: installed 0.6.13 standard", 0, "failed", None, None, None),
    "two_answers": ("pick: refused busy\npick: installed 0.6.13 standard", 15, "failed", None, None, None),
    "silent": ("", 0, "failed", None, None, None),
    # The counts are whole numbers and the flag 0 or 1, or the line is not read at all.
    "a_count_that_is_text": ("pick: offered older,release,convert3\npick: state converted 12 x 2 3 1\n"
                             "pick: installed 0.6.10 standard", 0, "failed", None, None, None),
    "a_negative_count": ("pick: offered older,release,convert3\npick: state converted 12 -1 2 3 1\n"
                         "pick: installed 0.6.10 standard", 0, "failed", None, None, None),
    "a_flag_of_two": ("pick: offered older,release,convert3\npick: state converted 12 1 2 3 2\n"
                      "pick: installed 0.6.10 standard", 0, "failed", None, None, None),
    "a_count_too_long": ("pick: offered older,release,convert3\npick: state converted 1234567890 1 2 3 1\n"
                         "pick: installed 0.6.10 standard", 0, "failed", None, None, None),
    "six_counts": ("pick: offered older,release,convert3\npick: state converted 12 1 2 3 1 0\n"
                   "pick: installed 0.6.10 standard", 0, "failed", None, None, None),
    "a_conversion_before_the_offer": (CONVERTED + "\npick: offered older,release,convert3\npick: installed 0.6.10 standard",
                                      0, "failed", None, [12, 1, 2, 3, 1], None),
}
for _reason in ("installed", "unreadable", "needs-force", "force-not-needed", "changed", "busy", "watcher-running",
                "state"):
    PICKS["refused_" + _reason] = ("  [!] no\npick: refused " + _reason, 15, "refused", _reason, None, None)

# name -> (the picked row, the version installed, whether the confirmation says Check for updates in that version
# brings you back). Its check stays in its edition and offers a release from v0.6.2 on, a pre-release only from
# v0.6.11-beta.2, the first bootstrap with Get-NewerPrerelease; v0.6.2 to v0.6.11-beta read releases/latest alone.
WAY_BACK = {
    "a_release_from_a_prerelease_that_offers_them": ("0.6.11 standard offered older,release,kept", "0.6.12-beta", True),
    "the_first_that_offers_prereleases": ("0.6.11-beta.2 standard offered older,prerelease,kept", "0.6.12-beta", True),
    "an_older_prerelease_of_this_line": ("0.6.12-alpha.2 standard offered older,prerelease,kept", "0.6.12-beta", True),
    "one_that_reads_latest_alone": ("0.6.11-beta standard offered older,prerelease,kept", "0.6.12-beta", False),
    "a_release_that_reads_latest_alone": ("0.6.10 standard offered older,release,convert3", "0.6.12-beta", False),
    "the_floor_from_a_prerelease": ("0.6.2 standard offered older,release,convert3", "0.6.12-beta", False),
    "the_floor_from_a_release": ("0.6.2 standard offered older,release,convert3", "0.6.12", True),
    "an_advanced_release_from_a_prerelease": ("0.6.11 advanced offered older,release,kept", "0.6.12-beta", True),
    "an_advanced_one_that_reads_latest_alone": ("0.6.11-alpha advanced offered older,prerelease,convert3,advanced-off",
                                                "0.6.12-beta", False),
    "another_edition_from_a_release": ("0.6.11 advanced offered older,release,kept,edition", "0.6.12", False),
    "the_standard_edition_from_the_advanced": ("0.6.10 standard offered older,release,convert3,edition", "0.6.12", False),
    "a_newer_one": ("0.6.13 standard offered newer,release,kept,latest", "0.6.12", False),
}

def rule_cases() -> list:
    """Every version of the version rule's table that is one line, and what a command line reads as more."""
    import test_version_rule
    cases = [(version, accepted) for version, accepted in test_version_rule.CASES
             if "\n" not in version and "\r" not in version]
    return cases + [("0.6.12-alpha -Force", False), ("0.6.12 -Edition Advanced", False), ("v0.6.12", False),
                    ("0.6.12\"", False), ("", False)]


class ParserTests(unittest.TestCase):
    def test_the_native_parser_replays_the_bootstrap_cases_and_version_rule(self):
        cases = json.loads((ROOT / "tests/data/version_dialog.json").read_text(encoding="utf-8"))
        for key, table in (("listings", VERSIONS), ("picks", PICKS), ("return", WAY_BACK)):
            with self.subTest(key=key):
                expected = [[name, *case] for name, case in table.items()]
                self.assertEqual(cases[key], expected)
        self.assertEqual(cases["versions"], [list(row) for row in rule_cases()])

    def test_the_window_reaches_no_network(self):
        for path in WINDOW.rglob("*.rs"):
            text = path.read_text(encoding="utf-8")
            for word in ("std::net", "TcpStream", "UdpSocket", "reqwest", "WinHttp", "HttpClient", "WebRequest"):
                with self.subTest(source=path, word=word):
                    self.assertNotIn(word, text)

    def test_every_english_word_is_the_catalogs(self):
        english = json.loads(ENGLISH.read_text(encoding="utf-8"))
        native = json.loads((CRATES / "car-words/locales/en.json").read_text(encoding="utf-8"))
        wanted = {key for key in english if key.startswith("pick.")} | {"action.pick_version"}
        self.assertEqual({key for key in native if key.startswith("pick.")}, wanted - {"action.pick_version"})
        for key in sorted(wanted):
            self.assertEqual(native[key], english[key], key)
        for key, said in (("diag.update_watcher_unknown", "Whether the watcher restarted could not be confirmed."),
                          ("edition.standard", "Standard"), ("edition.advanced", "Advanced")):
            with self.subTest(key):
                self.assertEqual(english[key], said)
                self.assertEqual(native[key], said)


class SourceTests(unittest.TestCase):
    def test_tools_keep_their_order_and_policy_gate(self):
        source = (ROOT / "src/rust/crates/car-window/src/diagnostics.rs").read_text(encoding="utf-8")
        self.assertIn('"action.demo",\n    "action.pick_version",\n    "action.detection_check",', source)
        self.assertIn('"action.check_updates" | "action.pick_version" => !d.busy.managed,', source)

    def test_the_listing_runs_through_bootstrap_and_install_needs_confirmation(self):
        source = (ROOT / "src/rust/crates/car-window/src/versions/runner.rs").read_text(encoding="utf-8")
        self.assertIn('let output = bootstrap::run(&root, &Request::listing(), None);', source)
        source = (ROOT / "src/rust/crates/car-window/src/versions.rs").read_text(encoding="utf-8")
        self.assertIn('Phase::Listing if accepted && self.selected().is_some() => {', source)
        self.assertIn('Phase::Confirm if accepted && d.busy.update() && d.stuck.is_none() => {', source)

    def test_only_an_older_or_other_edition_uses_force(self):
        source = (ROOT / "src/rust/crates/car-window/src/versions/parse.rs").read_text(encoding="utf-8")
        self.assertIn('if self.has("older") || self.has("edition") {\n            args.push("-Force".into())', source)
