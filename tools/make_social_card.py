"""
Build docs/social-card.png, the 1200x630 picture LinkedIn and other sites show when the dashboard link is shared.

    python tools/make_social_card.py

Every number comes from docs/data/dashboard_data.json, so the card always says what the dashboard says,
in the same terms (AI services revenue, traditional services revenue). Needs Playwright and Chrome.
"""
import asyncio
import json
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "social-card.png"


def card_values():
    d = json.loads((ROOT / "docs" / "data" / "dashboard_data.json").read_text())
    pool = sum(r["ai_runrate_mid_usd_bn"] for r in d["ai_pool"])
    inf = next(r for r in d["non_ai_vs_ai"] if r["company"] == "Infosys")["non_ai_growth_annualised_pct"]
    return {
        "headline_bn": f"${round(pool)} bn",
        "ai_pool_mid": f"${pool:.1f} bn",
        "infosys_traditional": f"{inf:+.1f}%".replace("-", "\u2212"),
        "gartner_ratio": f"{d['sizing_notes']['gartner_to_vendor_labelled_ratio']}\u00d7",
    }


def html(v):
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:1200px;height:630px;background:#1f3a68;font-family:Inter,"Segoe UI",Roboto,Arial,sans-serif;color:#fff}}
.k{{position:absolute;left:72px;top:64px;font-size:19px;letter-spacing:.14em;color:#a9c4f0}}
h1{{position:absolute;left:72px;top:100px;width:1050px;margin:0;font-size:47px;line-height:1.24;font-weight:700;letter-spacing:-.01em}}
.stats{{position:absolute;left:72px;top:390px;display:flex;gap:18px}}
.s{{width:340px;height:130px;box-sizing:border-box;padding:16px 20px;border:1px solid rgba(255,255,255,.16);border-radius:6px;background:rgba(255,255,255,.08)}}
.s b{{display:block;font-size:38px;font-weight:700;margin-bottom:6px}}.s span{{font-size:18.5px;line-height:1.35;color:#dbe6f8}}
.f{{position:absolute;left:72px;top:543px;font-size:17px;color:#a9c4f0}}
</style></head><body>
<div class="k">PORTFOLIO PROJECT 2 OF 2 · MARKET ANALYTICS &amp; COMPETITIVE DASHBOARD</div>
<h1>AI services are a {v['headline_bn']} business for eight IT services leaders. At TCS and Infosys they are replacing traditional services revenue.</h1>
<div class="stats">
<div class="s"><b>{v['ai_pool_mid']}</b><span>Eight firms' AI services revenue run-rate</span></div>
<div class="s"><b>{v['infosys_traditional']}</b><span>Infosys traditional services growth a year</span></div>
<div class="s"><b>{v['gartner_ratio']}</b><span>Gartner vs vendor-reported AI market</span></div>
</div>
<div class="f">Utkarsh Saxena · Python · SQL · Excel · Power BI · public data, graded evidence</div>
</body></html>"""


async def main():
    from playwright.async_api import async_playwright
    v = card_values()
    tmp = Path(tempfile.mkdtemp()) / "card.html"
    tmp.write_text(html(v), encoding="utf-8")
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    async with async_playwright() as p:
        b = await p.chromium.launch(**({"executable_path": chrome} if chrome else {}), args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1200, "height": 630})
        await pg.goto(tmp.as_uri())
        # the headline must fit in three lines, above the stat boxes
        h = await pg.evaluate("document.querySelector('h1').getBoundingClientRect().bottom")
        assert h < 380, f"headline runs into the stat boxes (bottom {h:.0f}px)"
        await pg.screenshot(path=str(OUT))
        await b.close()
    (ROOT / "outputs" / "social_card_values.json").write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {v}")


if __name__ == "__main__":
    asyncio.run(main())
