"""
Visual check of the dashboard: opens docs/index.html in Chrome at five screen widths,
light and dark, clicks every tab and fails if any chart text is clipped, overlaps other
text, is smaller than 10px, if a card scrolls sideways, or if the page logs an error.

    python tests/check_layout.py            # needs: pip install playwright + Google Chrome
    python tests/check_layout.py --shots    # also save screenshots to outputs/layout_shots/

Skips (exit 0) when Playwright or Chrome is not installed, so run_all.sh still works.
"""
import asyncio
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "docs" / "index.html").as_uri()
WIDTHS = [360, 390, 768, 1024, 1440]
TABS = ["overview", "market", "monetise", "trad", "position", "scenarios", "hyp", "method"]
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")

PROBE = """() => {
  const vis = e => e.offsetParent !== null, out = [];
  document.querySelectorAll('svg').forEach(sv => {
    if (!vis(sv)) return;
    const card = sv.closest('.card'); if (!card) return;
    const cb = card.getBoundingClientRect(), id = sv.parentElement.id;
    const ts = [...sv.querySelectorAll('text')].map(t => [t, t.getBoundingClientRect()]).filter(x => x[1].width);
    ts.forEach(([t, b]) => {
      if (b.left < cb.left + 3 || b.right > cb.right - 3) out.push(id + ': clipped "' + t.textContent + '"');
      if (b.height < 10) out.push(id + ': text under 10px "' + t.textContent + '"');
    });
    for (let i = 0; i < ts.length; i++) for (let j = i + 1; j < ts.length; j++) {
      const a = ts[i][1], c = ts[j][1];
      const ix = Math.min(a.right, c.right) - Math.max(a.left, c.left), iy = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
      if (ix > 1 && iy > 1) out.push(id + ': overlap "' + ts[i][0].textContent + '" / "' + ts[j][0].textContent + '"');
    }
  });
  document.querySelectorAll('.card,.tile,.so,.hc,.imp').forEach(c => {
    if (vis(c) && c.scrollWidth > c.clientWidth + 1 && !c.querySelector('.tableview.on')) out.push((c.id || c.className) + ': scrolls sideways');
  });
  if (document.documentElement.scrollWidth > innerWidth) out.push('page wider than the screen');
    // text cut short with an ellipsis ("…") is a visible flaw too
  document.querySelectorAll('body *').forEach(e => {
    if (e.offsetParent === null || !e.textContent.trim()) return;
    const cs = getComputedStyle(e);
    if (cs.textOverflow === 'ellipsis' && e.scrollWidth > e.clientWidth + 1) out.push('text cut off with "…": "' + e.textContent.trim().slice(0, 40) + '"');
  });
  return out;
}"""


async def run(shots: bool) -> list[str]:
    from playwright.async_api import async_playwright
    problems = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        import tempfile
        src = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        tmp = Path(tempfile.mkdtemp())
        # second pass with a wide fallback font, as a visitor whose device lacks the usual system fonts would see it
        for font in [None, '"DejaVu Sans", "Liberation Sans", Arial, sans-serif']:
          f = tmp / ("wide.html" if font else "index.html")
          f.write_text(src if not font else src.replace("</head>", f"<style>body, svg text {{ font-family: {font} !important; }}</style></head>", 1), encoding="utf-8")
          for scheme in ["light", "dark"]:
            for w in WIDTHS:
                page = await browser.new_page(viewport={"width": w, "height": 900}, color_scheme=scheme)
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                await page.route("**/gc.zgo.at/**", lambda r: r.abort())  # no analytics hits from tests
                await page.goto(f.as_uri())
                await page.wait_for_timeout(500)
                for tab in TABS:
                    await page.click(f'.tabs [data-tab="{tab}"]')
                    await page.wait_for_timeout(250)
                    problems += [f"{scheme} {w}px{' wide-font' if font else ''} {tab}: {x}" for x in await page.evaluate(PROBE)]
                    if shots:
                        d = ROOT / "outputs" / "layout_shots"
                        d.mkdir(parents=True, exist_ok=True)
                        await page.screenshot(path=str(d / f"{scheme}_{w}_{tab}{'_wide' if font else ''}.png"), full_page=True)
                problems += [f"{scheme} {w}px: page error {e}" for e in errors if "gc.zgo.at" not in e and "ERR_FAILED" not in e]
                await page.close()
        await browser.close()
    return problems


def main():
    try:
        import playwright  # noqa: F401
    except ImportError:
        print("layout check skipped: playwright not installed")
        return
    if not CHROME:
        print("layout check skipped: Chrome not found")
        return
    problems = asyncio.run(run("--shots" in sys.argv))
    for p in problems:
        print(p)
    if problems:
        sys.exit(f"layout check FAILED: {len(problems)} problem(s)")
    print(f"layout check passed: {len(WIDTHS)} widths x {len(TABS)} tabs x light/dark x 2 fonts, no clipped, overlapping or tiny text, no errors")


if __name__ == "__main__":
    main()
