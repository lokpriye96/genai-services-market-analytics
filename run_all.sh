#!/usr/bin/env bash
# Rebuild everything from the raw transcribed data, in order, then prove every public
# file agrees with the data. Stops at the first failure.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1   # never run tests from a stale cached copy
cd "$(dirname "$0")"
# 0. Take the latest Project 1 events (if the ai-ci-tracker repo sits next to this one)
if [ -f ../ai-ci-tracker/data/ci_events.csv ]; then python src/sync_p1.py; fi
python src/clean.py            # raw -> data/processed (types, derived values, AI pool estimates)
python src/build_db.py         # processed -> db/genai_services.db, runs sql/01-07 (fails if a quality check fails)
python src/analysis.py         # sizing, hypotheses, scenarios, text facts -> outputs/analysis, docs/data
python src/sync_text.py        # README figures <- outputs/analysis/facts.json (never typed by hand)
python src/build_excel.py      # Excel model with live formulas
python src/charts.py           # static PNG charts
python src/build_dashboard.py  # docs/index.html (GitHub Pages)
python tools/make_social_card.py  # docs/social-card.png, the link-preview picture, from the same data
python src/export_powerbi.py   # powerbi/*.csv star schema
node src/exec_slide.js         # outputs/Executive_Summary.pptx (needs: npm i pptxgenjs)
# Recalculate the workbook (cached values for viewers and for the Excel checks) and
# re-export the executive summary PDF + PNG from the slide just built, so no file is left behind.
tmp=$(mktemp -d)
soffice --headless --convert-to xlsx --outdir "$tmp" outputs/GenAI_Services_Market_Model.xlsx >/dev/null
mv "$tmp/GenAI_Services_Market_Model.xlsx" outputs/GenAI_Services_Market_Model.xlsx
soffice --headless --convert-to pdf --outdir outputs outputs/Executive_Summary.pptx >/dev/null
pdftoppm -png -r 110 -singlefile outputs/Executive_Summary.pdf outputs/Executive_Summary
rm -rf "$tmp"
# Checks: data, consistency of every public file, then the dashboard layout in Chrome
python -m pytest -q tests
python tests/check_layout.py
