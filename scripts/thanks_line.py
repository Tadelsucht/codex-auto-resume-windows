"""Write the README's thanks line from the contributors list, so that nobody edits the names by hand.

docs/CONTRIBUTORS.md has one bullet for each person who helped, in the order they first did. The README names the same
people in one sentence. Adding a name to that sentence by hand left "A and B, C" behind more than once, so the names and
what joins them are written here, in English and in Korean:

    python scripts/thanks_line.py            say which README differs from the list
    python scripts/thanks_line.py --write    write it

After a new bullet in CONTRIBUTORS.md and CONTRIBUTORS.ko.md run it with --write, then
`python scripts/ko_sync.py --reviewed README.md docs/CONTRIBUTORS.md`. tests/test_changelog_credits.py holds the result.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PAIRS = (("README.md", "docs/CONTRIBUTORS.md"), ("README.ko.md", "docs/CONTRIBUTORS.ko.md"))
PROFILE = "https://github.com/"
PERSON = re.compile(r"\[@([A-Za-z0-9-]{1,39})\]\(" + re.escape(PROFILE) + r"\1\)")
BULLET = re.compile(r"^- " + PERSON.pattern, re.MULTILINE)


def people(contributors: str) -> list[str]:
    """Everyone with a bullet of their own, in the list's order."""
    return [match.group(1) for match in BULLET.finditer(contributors)]


def joined(names: list[str], korean: bool) -> str:
    """The names as links: commas in Korean, commas and one "and" before the last in English."""
    links = ["[@%s](%s%s)" % (name, PROFILE, name) for name in names]
    if korean or len(links) < 2:
        return ", ".join(links)
    return "%s and %s" % (", ".join(links[:-1]), links[-1])


def written(readme: str, names: list[str]) -> str:
    """The README with its one sentence that names several people naming exactly `names`."""
    lines = readme.split("\n")
    found = [at for at, line in enumerate(lines) if len(PERSON.findall(line)) > 3]
    if len(found) != 1:
        raise ValueError("expected one line naming the contributors, found %d" % len(found))
    line = lines[found[0]]
    links = list(PERSON.finditer(line))
    before, after = line[:links[0].start()], line[links[-1].end():]
    # The generated ko branch keeps the Korean text under the English file name, so the words decide, not the name.
    korean = re.search("[가-힣]", before + after) is not None
    lines[found[0]] = before + joined(names, korean) + after
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true", help="write the sentence instead of only comparing it")
    parser.add_argument("--root", type=Path, default=ROOT)
    options = parser.parse_args(argv)
    different = 0
    for readme, contributors in PAIRS:
        path = options.root / readme
        if not path.is_file() or not (options.root / contributors).is_file():
            continue  # main and ko keep one language
        text = path.read_bytes().decode("utf-8")
        wanted = written(text, people((options.root / contributors).read_text(encoding="utf-8")))
        if wanted == text:
            print("same %s" % readme)
            continue
        different += 1
        if options.write:
            path.write_bytes(wanted.encode("utf-8"))
        print("%s %s" % ("wrote" if options.write else "differs", readme))
    return 1 if different and not options.write else 0


if __name__ == "__main__":
    sys.exit(main())
