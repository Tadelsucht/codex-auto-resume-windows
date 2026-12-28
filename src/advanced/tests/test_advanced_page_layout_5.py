"""The advanced page at every language and DPI, share 5 of five. See pagecase.LayoutCase."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pagecase  # noqa: E402


class LayoutTests(pagecase.LayoutCase):
    """The page in this module's share of the languages and scalings - and a canary that shows the audit finds what
    does not fit."""

    JOBS = pagecase.layout_jobs(5)
    CANARY = True

    def test_the_audit_finds_what_does_not_fit(self):
        # The native audit requires a measured width or height finding for
        # each of the three 400-character strings on the real page.
        self.assertEqual(self.records.count("canary WWWW NNNN TTTT"), 1)


if __name__ == "__main__":
    unittest.main()
