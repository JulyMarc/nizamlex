"""Post-build sanity gate for nizamlex (NZML-065 b.5a + validator).

Runs after `src/render/build.py` and BEFORE `scripts/deploy_pages.py`.
Fail-closed. Called from `scripts/release.py` as a new step with exit
code 6 on failure.

Checks (classes of regressions the 2026-12-23 incidents want to prevent):

  1. **File-count ceiling**   — Cloudflare Pages Direct Upload has a
     hard 20 000-file limit per deploy. Warn at 14 000, fail at 18 000.
     Lesson-fit: after NZML-065 b.4 ships `.json`/`.md` twins, the
     corpus roughly doubles; silent fail during a deploy with 20 001
     files is a very bad class of outage.

  2. **Single-build delta guard** — a release that adds +3 500 files
     in one go is almost always an unintended change (e.g. twin
     generation accidentally fires twice per page). Warn only. The
     last-known file count is persisted in
     `data/last_release_file_count.json` after every successful run.

  3. **Every `<link rel="alternate">` target exists**  — Neon's P0
     correction: relative `href="article-N.json"` inside
     `article-N/index.html` resolves to `/article-N/article-N.json`
     and 404s on every page. This check catches that class of bug
     before deploy. (No-op until b.4 lands the links.)

  4. **Every `.json` twin parses cleanly** — tests UTF-8, Arabic
     escape sequences, and generated-template correctness. (No-op
     until b.4 ships twins.)

  5. **Every `<script type="application/ld+json">` block parses** —
     catches JSON-LD escape bugs in the b.3 helper output.

  6. **`isBasedOn` URLs are well-formed** — every `isBasedOn` in any
     JSON-LD block must be an `https://` URL. (Degrades to no-op if
     no block carries the field yet.)

Exit codes:
  0 — all checks passed (warnings OK)
  6 — one or more fail-level checks failed (release blocked)
  7 — unexpected structural problem
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from dataclasses import dataclass, field

ROOT = pathlib.Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
STATE = ROOT / "data" / "last_release_file_count.json"

# Thresholds from NZML-065 validation (Fable + Neon):
#   CF Pages hard limit: 20 000 files/deploy.
#   Warn at 14k, fail at 18k — leaves headroom for one more act expansion.
CEILING_WARN = 14_000
CEILING_FAIL = 18_000
DELTA_WARN_FILES = 3_500   # +N files in a single deploy triggers a warn

LINK_ALTERNATE_RE = re.compile(
    r'<link\s+rel="alternate"[^>]*\shref="([^"]+)"', re.IGNORECASE
)
JSONLD_BLOCK_RE = re.compile(
    r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
IS_BASED_ON_RE = re.compile(r'"isBasedOn"\s*:\s*"([^"]+)"')


@dataclass
class CheckResult:
    name: str
    ok: bool = True
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def fail(self, msg: str) -> None:
        self.ok = False
        self.errors.append(msg)


def count_files() -> int:
    return sum(1 for _ in SITE.rglob("*") if _.is_file())


def check_file_count(n: int) -> CheckResult:
    chk = CheckResult("file_count_ceiling")
    if n >= CEILING_FAIL:
        chk.fail(f"{n} files ≥ {CEILING_FAIL} fail threshold (CF Pages hard limit 20 000)")
    elif n >= CEILING_WARN:
        chk.warn(f"{n} files ≥ {CEILING_WARN} warn threshold — plan twin-generation/R2 move")
    return chk


def check_delta(n: int) -> CheckResult:
    chk = CheckResult("single_build_delta")
    prev = None
    if STATE.exists():
        try:
            prev = int(json.loads(STATE.read_text()).get("count", 0))
        except Exception as e:
            chk.warn(f"could not read {STATE}: {e}")
            return chk
    if prev is not None and (n - prev) > DELTA_WARN_FILES:
        chk.warn(
            f"file count jumped {prev} → {n} (+{n - prev}) in one deploy — "
            f"confirm this is intentional"
        )
    return chk


def check_link_alternate_targets() -> CheckResult:
    """For every <link rel="alternate" href="..."> on every HTML page
    that TARGETS a `.json` or `.md` TWIN (NZML-065 b.4), confirm the
    target is a real file. Catches Neon's #6 bug — relative
    href="article-N.json" inside article-N/index.html resolves to
    /article-N/article-N.json → 404 on every page.

    Scope note: hreflang alternates that point at legacy decision or
    sub-article URLs are a separate pre-existing class (tracked under
    NZML-066). This check intentionally does NOT validate them — they
    predate NZML-065 and the fix is a render-logic update, not a gate
    tightening."""
    chk = CheckResult("link_alternate_twin_targets")
    checked = 0
    for html in SITE.rglob("*.html"):
        rel_page = html.relative_to(SITE)
        text = html.read_text(encoding="utf-8", errors="ignore")
        for href in LINK_ALTERNATE_RE.findall(text):
            if not (href.endswith(".json") or href.endswith(".md")):
                continue
            checked += 1
            if href.startswith("data:") or href.startswith("mailto:"):
                continue
            if href.startswith("http://") or href.startswith("https://"):
                prefix = "https://nizamlex.com"
                if not href.startswith(prefix):
                    continue
                site_rel = href[len(prefix):].lstrip("/")
            elif href.startswith("/"):
                site_rel = href.lstrip("/")
            else:
                site_rel = (rel_page.parent / href).as_posix()
            target = SITE / site_rel
            if not target.exists():
                chk.fail(
                    f"{rel_page}: <link rel=\"alternate\" href=\"{href}\"> "
                    f"→ {site_rel} not found"
                )
    chk.name = f"link_alternate_twin_targets ({checked} checked)"
    return chk


def check_jsonld_parses() -> CheckResult:
    """Every <script type="application/ld+json"> block on every HTML
    page must parse as JSON. Catches Arabic escape bugs and template
    breakage in the b.3 helper output."""
    chk = CheckResult("jsonld_parses")
    n = 0
    for html in SITE.rglob("*.html"):
        rel_page = html.relative_to(SITE)
        text = html.read_text(encoding="utf-8", errors="ignore")
        for i, block in enumerate(JSONLD_BLOCK_RE.findall(text)):
            n += 1
            try:
                json.loads(block)
            except json.JSONDecodeError as e:
                chk.fail(f"{rel_page} block {i}: {e}")
                return chk  # first failure is enough info
    chk.name = f"jsonld_parses ({n} blocks)"
    return chk


def check_json_twins_parse() -> CheckResult:
    """Every `.json` file we ship under site/ (excluding built-in tool
    paths like _redirects) must parse."""
    chk = CheckResult("json_twins_parse")
    n = 0
    for p in SITE.rglob("*.json"):
        n += 1
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            chk.fail(f"{p.relative_to(SITE)}: {e}")
            return chk
    chk.name = f"json_twins_parse ({n} files)"
    return chk


def check_isbasedon_wellformed() -> CheckResult:
    """Every `"isBasedOn": "..."` value inside a JSON-LD block must be
    an https:// URL (never bare path, never http://)."""
    chk = CheckResult("isbasedon_wellformed")
    hits = 0
    for html in SITE.rglob("*.html"):
        text = html.read_text(encoding="utf-8", errors="ignore")
        for url in IS_BASED_ON_RE.findall(text):
            hits += 1
            if not url.startswith("https://"):
                chk.fail(f"{html.relative_to(SITE)}: isBasedOn={url!r}")
                return chk
    chk.name = f"isbasedon_wellformed ({hits} values)"
    return chk


def persist_state(n: int) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"count": n, "ok": True}, indent=2))


def main() -> int:
    if not SITE.exists():
        print(f"ERROR: {SITE} not found — did build.py run?")
        return 7

    n_files = count_files()
    print("=" * 70)
    print(f"Build sanity gate · {SITE.relative_to(ROOT)} · {n_files} files")
    print("=" * 70)

    checks = [
        check_file_count(n_files),
        check_delta(n_files),
        check_link_alternate_targets(),
        check_jsonld_parses(),
        check_json_twins_parse(),
        check_isbasedon_wellformed(),
    ]

    n_fail = 0
    for chk in checks:
        tag = "PASS" if chk.ok else "FAIL"
        print(f"[{tag}] {chk.name}")
        for w in chk.warnings:
            print(f"       WARN:  {w}")
        for e in chk.errors:
            print(f"       ERROR: {e}")
        if not chk.ok:
            n_fail += 1

    print("-" * 70)
    if n_fail:
        print(f"GATE BLOCKED — {n_fail} failing check(s).")
        return 6
    persist_state(n_files)
    print("GATE CLEAR.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
