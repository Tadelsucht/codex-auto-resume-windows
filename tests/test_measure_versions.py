import unittest
from pathlib import Path

from measure import versions


class MeasureVersionsTest(unittest.TestCase):
    def test_release_argument_preserves_windows_path(self):
        release = versions.parse_release(r"v0.6.29,advanced,D:\release files\advanced")
        self.assertEqual((release.version, release.edition), ("v0.6.29", "advanced"))
        self.assertEqual(release.root, Path(r"D:\release files\advanced"))
        for value in ("v0.6.29,other,build", "v0.6.29,standard,", "user,standard,build"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                versions.parse_release(value)

    def test_summary_uses_inclusive_quartiles(self):
        self.assertEqual(versions.summary([40, 10, 30, 20]),
                         {"n": 4, "p25": 17.5, "median": 25, "p75": 32.5})
        self.assertEqual(versions.summary([12]), {"n": 1, "p25": 12, "median": 12, "p75": 12})
        self.assertEqual(versions.summary([]), {"n": 0, "p25": None, "median": None, "p75": None})

    def test_rounds_reverse_release_order(self):
        self.assertEqual(list(versions.rounds("ABC", 3)),
                         [("A", "B", "C"), ("C", "B", "A"), ("A", "B", "C")])

    def test_opening_uses_snapshot_and_rejects_invalid_numbers(self):
        self.assertEqual(versions.opening_numbers(
            b'{"first_frame_ms":4,"snapshot_ms":10.5,"private_bytes":300}'), (10.5, 300))
        for bad in (b'{}', b'{"snapshot_ms":NaN,"private_bytes":8}',
                    b'{"snapshot_ms":4,"private_bytes":true}'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                versions.opening_numbers(bad)

    def test_once_recognizes_only_the_guarded_tick_exit(self):
        tick = (b"watcher started\ninitialising Codex adapter failed (ConfigError); "
                b"no submission was made\nwatcher stopped\n")
        self.assertTrue(versions.once_completed(1, tick))
        self.assertFalse(versions.once_completed(1, b"watcher started\nwatcher stopped"))
        self.assertFalse(versions.once_completed(1, tick.replace(b"ConfigError", b"OSError")))
        self.assertFalse(versions.once_completed(2, tick))


if __name__ == "__main__":
    unittest.main()
