"""Visual smoke test for nizamlex.com. Run after every UI/CSS deploy.

Renders five representative page types in desktop + mobile viewports, saves
PNGs to /tmp/nizamlex-smoke/, then prints a short report. Checks that are
cheap to automate (overflow, empty sections, broken refs) run inline; the
rest is a visual review of the screenshots by the developer.

Usage:
  python3 scripts/smoke.py             # against prod (https://nizamlex.com)
  python3 scripts/smoke.py --local     # against http://127.0.0.1:8787
"""
import argparse
import asyncio
import pathlib
import sys

from playwright.async_api import async_playwright

PAGES = [
    ("home-en",       "/en/"),
    ("home-ar",       "/ar/"),
    ("vat-group",     "/en/sa/vat/"),
    ("law-single",    "/en/sa/vat/law/"),
    ("law-ar",        "/ar/sa/vat/law/"),
    ("article-en",    "/en/sa/vat/law/article-1/"),
    ("article-ar",    "/ar/sa/vat/law/article-1/"),
    ("decisions",     "/en/sa/vat/decisions/"),
    ("about",         "/en/about/"),
]

VIEWPORTS = [("desktop", 1280, 820), ("mobile", 375, 740)]


async def check_page(page, url: str) -> list[str]:
    """Return a list of issue strings for this rendered page."""
    issues: list[str] = []

    # Horizontal overflow
    h_overflow = await page.evaluate(
        "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    if h_overflow > 2:
        issues.append(f"horizontal overflow: {h_overflow}px")

    # Empty elements that should contain content
    empties = await page.evaluate(
        """() => {
          const sel = ['ul.act-list', '.law-body', '.article-page', 'nav.law-nav'];
          const out = [];
          for (const s of sel) {
            document.querySelectorAll(s).forEach(el => {
              if (el.textContent.trim().length < 2) out.push(s);
            });
          }
          return out;
        }"""
    )
    for s in empties:
        issues.append(f"empty element matching {s}")

    # Links to # (broken anchors)
    broken_links = await page.evaluate(
        """() => {
          const out = [];
          document.querySelectorAll('a[href]').forEach(a => {
            const h = a.getAttribute('href');
            if (h === '#' || h === 'javascript:void(0)') out.push(a.textContent.trim().slice(0,40));
          });
          return out.slice(0, 5);
        }"""
    )
    for b in broken_links:
        if b not in ("", "#"):
            issues.append(f"broken-link placeholder: '{b}'")

    # Document title must contain brand
    title = await page.title()
    if "NizamLex" not in title:
        issues.append(f"title missing brand: {title!r}")

    # Any text outside viewport on the right (clipped)
    clipped = await page.evaluate(
        """() => {
          const w = document.documentElement.clientWidth;
          const out = [];
          document.querySelectorAll('h1, h2, p, li').forEach(el => {
            const r = el.getBoundingClientRect();
            if (r.right > w + 4 && el.textContent.trim().length > 0) {
              out.push(el.tagName + ': ' + el.textContent.trim().slice(0, 40));
            }
          });
          return out.slice(0, 3);
        }"""
    )
    for c in clipped:
        issues.append(f"clipped: {c}")

    return issues


async def main(base: str, out_dir: pathlib.Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    total_issues = 0
    report: list[str] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for vp_name, vw, vh in VIEWPORTS:
            ctx = await browser.new_context(
                viewport={"width": vw, "height": vh}, device_scale_factor=1
            )
            page = await ctx.new_page()
            for name, path in PAGES:
                url = f"{base}{path}?nocache={asyncio.get_event_loop().time():.0f}"
                try:
                    await page.goto(url, wait_until="networkidle", timeout=20000)
                    await page.wait_for_timeout(300)
                except Exception as e:
                    report.append(f"[{vp_name}] {name:12s} LOAD ERROR: {e}")
                    total_issues += 1
                    continue
                issues = await check_page(page, url)
                fp = out_dir / f"{vp_name}-{name}.png"
                await page.screenshot(path=str(fp), full_page=False)
                status = "OK" if not issues else f"{len(issues)} issue"
                report.append(f"[{vp_name}] {name:12s} {status:9s} {fp.name}")
                if issues:
                    total_issues += len(issues)
                    for i in issues:
                        report.append(f"    · {i}")
            await ctx.close()
        await browser.close()

    print("\n".join(report))
    print(f"\n{'OK' if not total_issues else f'FAILED: {total_issues} issue(s)'}")
    print(f"screenshots in {out_dir}")
    return 0 if total_issues == 0 else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true", help="hit http://127.0.0.1:8787")
    ap.add_argument("--out", default="/tmp/nizamlex-smoke", help="screenshot dir")
    args = ap.parse_args()
    base = "http://127.0.0.1:8787" if args.local else "https://nizamlex.com"
    out = pathlib.Path(args.out)
    sys.exit(asyncio.run(main(base, out)))
