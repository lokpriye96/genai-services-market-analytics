"""
Write the figures that change with the data into the README.

    python src/sync_text.py          # rewrite README.md from outputs/analysis/facts.json
    python src/sync_text.py --check  # only report; exit 1 if anything is out of date

Each changeable figure in README.md sits between markers that GitHub does not show:
    <!--f:rho_events_growth-->−0.45<!--/f-->
The text between the markers is replaced with the current value of that fact, so a
figure in the README can never fall behind the data. An unknown key fails loudly.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FACTS = ROOT / "outputs" / "analysis" / "facts.json"
TARGETS = [ROOT / "README.md"]
MARK = re.compile(r"<!--f:([a-z0-9_]+)-->(.*?)<!--/f-->", re.S)


def sync(text: str, facts: dict) -> tuple[str, list[str]]:
    changes = []

    def put(m):
        key, old = m.group(1), m.group(2)
        if key not in facts:
            raise SystemExit(f"unknown fact '{key}' in a marker; add it to text_facts() in src/analysis.py")
        new = facts[key]
        if old != new:
            changes.append(f"{key}: '{old}' -> '{new}'")
        return f"<!--f:{key}-->{new}<!--/f-->"

    return MARK.sub(put, text), changes


def main():
    facts = json.loads(FACTS.read_text())
    check = "--check" in sys.argv
    stale = False
    for path in TARGETS:
        text = path.read_text()
        new, changes = sync(text, facts)
        for c in changes:
            print(f"{path.name}: {c}")
        if changes:
            stale = True
            if not check:
                path.write_text(new)
    if check and stale:
        sys.exit(1)
    print("README figures " + ("out of date" if stale and check else "in sync with the data"))


if __name__ == "__main__":
    main()
