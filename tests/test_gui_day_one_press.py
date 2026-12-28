"""Reference and native translations. Input handling runs in car-window app/arrival/aside.rs."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "src"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import dayeggprobe  # noqa: E402

KOREAN = {"new_year": "새해에도 끊기면 제가 이어 둘게요. 올해도 잘 부탁해요.",
          "seollal": "새해 복 많이 받으세요. 끊겨도 제가 이어 둘게요.",
          "birthday": "오늘은 제 생일이에요. 함께해 주셔서 고마워요.",
          "chuseok": "풍성한 한가위 보내세요. 쉬는 동안 끊겨도 제가 이어 둘게요.",
          "christmas": "메리 크리스마스! 끊겨도 제가 이어 둘게요."}
ENGLISH = {"new_year": "A new year, the same promise: if it stops, I'll pick it up.",
           "seollal": "Happy Lunar New Year. If it stops, I'll pick it up.",
           "birthday": "It's my birthday today. Thank you for keeping me around.",
           "chuseok": "Happy Chuseok. Rest well; if it stops, I'll pick it up.",
           "christmas": "Merry Christmas. If it stops, I'll pick it up."}


class DayOnePressCatalogTests(unittest.TestCase):
    def test_every_catalog_has_the_five_sentences(self):
        dayeggprobe.check_catalogs(self, "status.aside_day_", KOREAN, ENGLISH)


if __name__ == "__main__":
    unittest.main()
