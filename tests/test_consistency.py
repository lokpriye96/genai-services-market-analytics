"""
Consistency tests: every public file must agree with the data. Run:
    python -m pytest -q tests/test_consistency.py

Project 1 changes every week, so after each refresh these tests prove that no
README line, slide, PDF, Excel check or dashboard page still quotes an old figure.
A failure names the file and the stale value.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import sync_text  # noqa: E402

FACTS = json.loads((ROOT / "outputs" / "analysis" / "facts.json").read_text())
STATS = json.loads((ROOT / "outputs" / "analysis" / "stats.json").read_text())
DATA = json.loads((ROOT / "docs" / "data" / "dashboard_data.json").read_text())
SNAP = json.loads((ROOT / "data" / "raw" / "p1_snapshot.json").read_text())
P1_REPO = ROOT.parent / "ai-ci-tracker"
MARK = re.compile(r"<!--f:[a-z0-9_]+-->|<!--/f-->")

# Values public text may quote. Anything else that looks like the same kind of figure is stale.
RHOS = {f"{STATS[k]:.2f}".replace("-", "−") for k in STATS if k.startswith("spearman")}
PS = {f"{STATS[k]:.2f}" for k in STATS if k.startswith("p_value")} | {f"{STATS[k]:.1f}" for k in STATS if k.startswith("p_value")}
EVENT_COUNTS = {str(SNAP["events_verified"])} | {str(m["p1_events"]) for m in DATA["momentum"]}


def _norm(t: str) -> str:
    return MARK.sub("", t).replace("-0.", "−0.")


def _scan(name: str, text: str) -> list[str]:
    """Return every correlation, p-value or event count in `text` that the data does not support."""
    t = _norm(text)
    bad = []
    for m in re.finditer(r"(?:ρ\s*=?\s*|correlat\w*\s+(?:of\s+)?|\(\s*)(−0\.\d\d)\b", t):
        if m.group(1) not in RHOS:
            bad.append(f"{name}: correlation {m.group(1)} (data has {sorted(RHOS)})")
    for m in re.finditer(r"(?:\bp\s*[≈=]\s*|≈\s*)(0\.\d{1,2})\b", t):
        if m.group(1) not in PS:
            bad.append(f"{name}: p-value {m.group(1)} (data has {sorted(PS)})")
    for m in re.finditer(r"\b(\d{2,3})(?:-event|\s+verified(?:\s+\w+)?\s+events|\s+events)\b", t):
        if m.group(1) not in EVENT_COUNTS:
            bad.append(f"{name}: event count {m.group(1)} (data has {SNAP['events_verified']})")
    return bad


def _pdf_text(p: Path) -> str:
    if not shutil.which("pdftotext"):
        pytest.skip("pdftotext not installed")
    return subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True, check=True).stdout


def _pptx_text(p: Path) -> str:
    from pptx import Presentation
    out = []
    for slide in Presentation(str(p)).slides:
        for sh in slide.shapes:
            if sh.has_text_frame:
                out.append(sh.text_frame.text)
            if getattr(sh, "has_chart", False) and sh.has_chart and sh.chart.has_title:
                out.append(sh.chart.chart_title.text_frame.text)
    return "\n".join(out)


# ---------------------------------------------------------------- prevent: README is generated
def test_readme_figures_match_data():
    text = (ROOT / "README.md").read_text()
    _, changes = sync_text.sync(text, FACTS)
    assert not changes, "README out of date (run src/sync_text.py): " + "; ".join(changes)


# ---------------------------------------------------------------- detect: public text
def test_readme_has_no_stale_figures():
    assert not _scan("README.md", (ROOT / "README.md").read_text())


def test_guides_have_no_stale_figures():
    bad = []
    for p in (ROOT / "guides").glob("*.md"):
        bad += _scan(f"guides/{p.name}", p.read_text())
    assert not bad, bad


def test_dashboard_template_has_no_typed_event_figures():
    """The dashboard builds every event figure from the data; none may be typed into the template."""
    t = (ROOT / "src" / "dashboard_template.html").read_text()
    assert not re.search(r"\b\d{2,3} (?:verified )?events", t), "event count typed into dashboard_template.html"
    assert not re.search(r"[−-]0\.\d\d\b", re.sub(r"\.toFixed\(2\)", "", t)), "correlation typed into dashboard_template.html"


def test_dashboard_page_carries_current_data():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    m = re.search(r"const D = (\{.*?\});\n", html, re.S)
    assert m, "no inlined data in docs/index.html"
    assert json.loads(m.group(1).replace("<\\/", "</")) == DATA, "docs/index.html is older than dashboard_data.json: run src/build_dashboard.py"
    assert DATA["p1_snapshot"] == SNAP
    assert len(DATA["p1_events"]) == SNAP["events_verified"]


def test_executive_summary_pdf_matches_slide_and_data():
    pptx_t = _pptx_text(ROOT / "outputs" / "Executive_Summary.pptx")
    pdf_t = _pdf_text(ROOT / "outputs" / "Executive_Summary.pdf")
    assert not _scan("Executive_Summary.pptx", pptx_t)
    assert not _scan("Executive_Summary.pdf", pdf_t)
    num = re.compile(r"\d+(?:[.,]\d+)*%?")  # signs are covered by _scan; ranges like 13.2-18.9 split cleanly
    missing = {n for n in num.findall(_norm(pptx_t))} - {n for n in num.findall(_norm(pdf_t).replace("\n", " "))}
    assert not missing, f"Executive_Summary.pdf is older than the .pptx: missing {sorted(missing)[:10]} (re-export the PDF)"


def test_excel_checks_all_true_after_recalc():
    wb = openpyxl.load_workbook(ROOT / "outputs" / "GenAI_Services_Market_Model.xlsx", data_only=True)
    rows = [r for r in wb["Checks"].iter_rows(min_row=4, values_only=True) if r[0]]
    assert rows, "no checks found"
    not_calc = [r[0] for r in rows if r[1] is None]
    assert not not_calc, f"workbook not recalculated (cached values empty): {not_calc}"
    failing = [r[0] for r in rows if r[1] is not True]
    assert not failing, f"Excel checks failing: {failing}"
    assert any(str(SNAP["events_verified"]) in str(r[0]) for r in rows), "Excel event check does not use the current count"


# ---------------------------------------------------------------- cross-project
def test_p1_snapshot_matches_event_file():
    ev = pd.read_csv(ROOT / "data" / "raw" / "p1_ci_events.csv")
    assert SNAP["events_verified"] == int((ev.validation_status == "Verified").sum())


@pytest.mark.skipif(not (P1_REPO / "data" / "ci_events.csv").exists(), reason="Project 1 repo not checked out next to this one")
def test_p1_copy_is_current():
    same = (P1_REPO / "data" / "ci_events.csv").read_bytes() == (ROOT / "data" / "raw" / "p1_ci_events.csv").read_bytes()
    assert same, "Project 1 events changed: run src/sync_p1.py and rebuild (run_all.sh)"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))


# The LinkedIn/link-preview image (docs/social-card.png) is a picture, so its numbers cannot drift silently:
# tools/make_social_card.py records the values it drew; they must equal what the data says now.
def test_social_card_numbers_match_data():
    import importlib.util
    spec = importlib.util.spec_from_file_location("card", ROOT / "tools" / "make_social_card.py")
    card = importlib.util.module_from_spec(spec); spec.loader.exec_module(card)
    drawn = json.loads((ROOT / "outputs" / "social_card_values.json").read_text(encoding="utf-8"))
    now = card.card_values()
    assert drawn == now, f"docs/social-card.png shows {drawn}, data says {now}: run tools/make_social_card.py"


def test_preview_image_version_matches_card():
    """The page points sites like LinkedIn at social-card.png?v=<hash of the card>; a stale version means they keep the old picture."""
    import hashlib, re
    ver = hashlib.sha256((ROOT / "docs" / "social-card.png").read_bytes()).hexdigest()[:10]
    page = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    found = set(re.findall(r"social-card\.png\?v=([0-9a-f]+)", page))
    assert found == {ver}, f"index.html points at card version {found}, the card is {ver}: rerun src/build_dashboard.py"
