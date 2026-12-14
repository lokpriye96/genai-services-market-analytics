"""
Copy the Project 1 event file into this project and record when it was taken.

    python src/sync_p1.py [path/to/ai-ci-tracker]

Writes data/raw/p1_ci_events.csv (byte-for-byte copy) and data/raw/p1_snapshot.json
(as-of date = the date of Project 1's last commit that changed its event file, the
P1 commit hash and the verified-event count). Every "N events, as of <date>" line in
the dashboard and README is generated from this file, never typed by hand.
"""
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P1 = ROOT.parent / "ai-ci-tracker"
DST = ROOT / "data" / "raw" / "p1_ci_events.csv"
SNAP = ROOT / "data" / "raw" / "p1_snapshot.json"


def main():
    p1 = Path(sys.argv[1]) if len(sys.argv) > 1 else P1
    SRC = p1 / "data" / "ci_events.csv"
    if not SRC.exists():
        sys.exit(f"Project 1 event file not found: {SRC}")
    shutil.copyfile(SRC, DST)
    log = subprocess.run(["git", "-C", str(p1), "log", "-1", "--format=%h %cI", "--", "data/ci_events.csv"],
                         capture_output=True, text=True, check=True).stdout.split()
    ev = pd.read_csv(DST)
    snap = {
        "as_of": dt.datetime.fromisoformat(log[1]).date().isoformat(),
        "p1_commit": log[0],
        "events_verified": int((ev.validation_status == "Verified").sum()),
        "events_in_file": int(len(ev)),
    }
    SNAP.write_text(json.dumps(snap, indent=2) + "\n")
    print(json.dumps(snap))


if __name__ == "__main__":
    main()
