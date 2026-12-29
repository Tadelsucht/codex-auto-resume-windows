"""The advanced page at every language and DPI, share 1 of five. See pagecase.LayoutCase."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pagecase  # noqa: E402


class LayoutTests(pagecase.LayoutCase):
    """The page in this module's share of the languages and scalings."""

    JOBS = pagecase.layout_jobs(1)


if __name__ == "__main__":
    unittest.main()
