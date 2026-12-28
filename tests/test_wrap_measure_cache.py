"""Catalog samples for car-platform/src/ui/text/wrapping.rs.

DirectWrite tests compare fresh and shared layouts in both reading directions.
"""
import re
import unittest

from codex_auto_resume import l10n

LANGUAGES = ("en", "ja", "zh-CN", "ko")
HANGUL = re.compile("[\uac00-\ud7af\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\ud7b0-\ud7ff]")


def texts(locale: str, count: int = 14) -> list:
    """The catalog's longest texts without Korean - those wrap - and a few of its shortest, which do not."""
    found = sorted({value for value in l10n.catalog(locale).values()
                    if isinstance(value, str) and value.strip() and not HANGUL.search(value)}, key=lambda t: (len(t), t))
    if len(found) <= count:
        return found
    return found[:4] + found[-(count - 4):]


class RememberedAnswerTests(unittest.TestCase):
    def test_every_language_has_texts_that_wrap(self):
        for locale in LANGUAGES:
            with self.subTest(locale=locale):
                self.assertGreaterEqual(len(texts(locale)), 10 if locale != "ko" else 5)


if __name__ == "__main__":
    unittest.main()
