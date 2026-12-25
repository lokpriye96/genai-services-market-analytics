"""
Terminology guard (23 Dec 2026). The three projects use one vocabulary, so a reader understands them in one go:
  * "AI services revenue": revenue from AI work clients pay for (never a bare "AI revenue" in our own text);
  * "traditional services revenue": total revenue minus AI services revenue (never "core", "core revenue" or "core AI");
  * "revenue" (or the exact metric), never "money", in business wording (25 Dec 2026). "post-money"/"pre-money" valuations are fine.
A company's own metric name stays as the company uses it (HCLTech's and Accenture's "advanced AI revenue").
This test fails the build if the old terms come back in the projects' own analysis text.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = "README.md guides/DATA_DICTIONARY.md guides/POWERBI_GUIDE.md guides/VERIFICATION_CHECKLIST.md src/dashboard_template.html src/analysis.py src/build_excel.py src/charts.py src/exec_slide.js".split()
DECKS = "outputs/Executive_Summary.pptx".split()
CORE = re.compile(r"\bcore\b(?!\.xml)", re.I)
MONEY = re.compile(r"(?<![A-Za-z-])money\b", re.I)
AI_REV = re.compile(r"(?<![A-Za-z-])(?<!advanced )(?<!Advanced )(?<!agentic )(?<!Agentic )AI revenue\b")


def _deck_text(p):
    from pptx import Presentation
    out = []
    for sl in Presentation(p).slides:
        for sh in sl.shapes:
            if sh.has_text_frame:
                out.append(sh.text_frame.text)
            if getattr(sh, "has_table", False) and sh.has_table:
                out += [c.text for r in sh.table.rows for c in r.cells]
            if getattr(sh, "has_chart", False) and sh.has_chart:
                if sh.chart.has_title:
                    out.append(sh.chart.chart_title.text_frame.text)
                out += [s.name for pl in sh.chart.plots for s in pl.series]
        if sl.has_notes_slide:
            out.append(sl.notes_slide.notes_text_frame.text)
    return "\n".join(out)


def _hits(name, text):
    bad = []
    for i, line in enumerate(text.split("\n"), 1):
        for rx, what in ((CORE, "core"), (AI_REV, "bare 'AI revenue'"), (MONEY, "money")):
            for m in rx.finditer(line):
                bad.append(f"{name}:{i}: {what}: ...{line[max(0, m.start() - 40):m.end() + 40].strip()}...")
    return bad


def test_project_text_uses_the_agreed_terms():
    bad = []
    for f in FILES:
        bad += _hits(f, (ROOT / f).read_text(encoding="utf-8"))
    for d in DECKS:
        bad += _hits(d, _deck_text(ROOT / d))
    assert not bad, "Old terms found (use 'AI services revenue' and 'traditional services revenue'):\n" + "\n".join(bad[:30])
