"""Compare the Dashboard's native strings with every tracked reference catalog."""
import json
from pathlib import Path

import srcscan


def check_catalogs(case, prefix, korean, english=None):
    names = srcscan.tracked()
    reference = "src/%s/locales/" % srcscan.PACKAGE
    native = "src/rust/crates/car-words/locales/"

    def catalogs(folder):
        return {Path(name).stem: srcscan.ROOT / name for name in names
                if name.startswith(folder) and name.endswith(".json")}

    before = catalogs(reference)
    after = {path.stem: path for path in (srcscan.ROOT / native).glob("*.json")}
    case.assertEqual(len(before), 22)
    case.assertEqual(set(after), set(before))
    for locale, path in before.items():
        old = json.loads(path.read_text(encoding="utf-8"))
        new = json.loads(after[locale].read_text(encoding="utf-8"))
        for day, words in korean.items():
            with case.subTest(locale=locale, day=day):
                key = prefix + day
                case.assertTrue(old.get(key))
                case.assertEqual(new[key], old[key])
                if locale == "ko":
                    case.assertEqual(new[key], words)
                if locale == "en" and english:
                    case.assertEqual(new[key], english[day])
