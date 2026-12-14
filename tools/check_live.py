"""
Live check: prove the published GitHub Pages site serves exactly the files in docs/.

    python tools/check_live.py              # compare every file under docs/ with the live site
    python tools/check_live.py --wait 600   # keep retrying for up to 600 s (the site takes a few minutes to publish)

Fetches each file directly (no JavaScript runs, so visitor analytics are not touched) and
compares its SHA-256 with the repo copy. Exits 1 and lists every stale or missing file.
Runs on GitHub after each Pages deploy and daily (.github/workflows/live-check.yml).
"""
import hashlib
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
BASE = "https://lokpriye96.github.io/" + ROOT.name + "/"
SKIP = {".nojekyll"}


def live_sha(rel: str) -> str | None:
    url = BASE + rel + f"?nocache={int(time.time())}"
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "live-check"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return hashlib.sha256(r.read()).hexdigest()
    except Exception:
        return None


def check() -> list[str]:
    bad = []
    for p in sorted(DOCS.rglob("*")):
        if p.is_dir() or p.name in SKIP:
            continue
        rel = p.relative_to(DOCS).as_posix()
        got = live_sha(rel)
        if got is None:
            bad.append(f"missing online: {rel}")
        elif got != hashlib.sha256(p.read_bytes()).hexdigest():
            bad.append(f"stale online: {rel}")
    return bad


def main():
    wait = int(sys.argv[sys.argv.index("--wait") + 1]) if "--wait" in sys.argv else 0
    deadline = time.time() + wait
    while True:
        bad = check()
        if not bad or time.time() >= deadline:
            break
        time.sleep(30)
    for b in bad:
        print(b)
    if bad:
        sys.exit(f"live check FAILED for {BASE}: {len(bad)} file(s) differ from the repo")
    n = sum(1 for p in DOCS.rglob('*') if p.is_file() and p.name not in SKIP)
    print(f"live check passed: all {n} files under docs/ match {BASE}")


if __name__ == "__main__":
    main()
