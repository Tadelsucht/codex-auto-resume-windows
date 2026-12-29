"""Reference and native translations. Input handling runs in car-window app/arrival/aside.rs."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "src"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import dayeggprobe  # noqa: E402

KOREAN = {"new_year": "올해 첫 대화도 제가 지켜볼게요.", "seollal": "세뱃돈 대신, 멈춘 대화를 이어 드릴게요.",
          "birthday": "생일 축하해 주셔서 고마워요! 촛불은 제가 끌게요.", "chuseok": "보름달처럼 꽉 찬 하루 보내세요.",
          "christmas": "메리 크리스마스! 오늘은 눈이 많이 와요."}


class DaySixPressSourceTests(unittest.TestCase):
    def test_every_catalog_has_the_five_sentences(self):
        dayeggprobe.check_catalogs(self, "status.aside_egg_", KOREAN)


if __name__ == "__main__":
    unittest.main()
