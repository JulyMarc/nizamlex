"""NZML-071 — Phase 2A stale act-level metadata audit.

Fable round-2 flagged that Phase 2A acts systematically ship with
`act.effective_date` ≈ 2020-ish while per-article content already reflects
2024-2025 content. Neon round-3 then showed `sa-cit-law.phase2a.json`
originates from a 2018 GSTC PDF (`gstc.gov.sa/.../INCOME.pdf`) and is
missing Royal Decrees M/52 + M/153 of 1441H entirely.

This script:
  - For every `*.phase2a.json`, extracts:
      act.id, act.effective_date, act.official_source,
      articles[*].effective_date (min/max/median across populated ones),
      articles[*].source_note (distinct set, abbreviated to domain).
  - Flags mismatches:
      FRESH  — act.effective_date is within 365 days of max article date,
               OR max article date ≥ 2024-01-01.
      STALE  — act.effective_date ≤ (max article date − 365 days)
               AND max article date ≥ act.effective_date.
      UNKNOWN — missing dates make a verdict impossible.
  - Additionally flags acts whose `official_source` domain is NOT
    `zatca.gov.sa` (e.g. `gstc.gov.sa/.../INCOME.pdf` for CIT) — these
    are "snapshot from a secondary source"; we want ZATCA-direct ingest.

Output: `docs/phase2a-metadata-audit-2026-12-23.md` + stdout summary.

Run: python3 scripts/audit_phase2a_metadata.py
"""
from __future__ import annotations

import argparse
import glob
import json
import pathlib
import re
import statistics
import sys
from collections import Counter
from datetime import date, datetime
from urllib.parse import urlparse

ROOT = pathlib.Path(__file__).resolve().parents[1]
PHASE2A_GLOB = str(ROOT / "data" / "extracted" / "*.phase2a.json")
PDFTOTEXT_GLOB = str(ROOT / "data" / "extracted" / "*.pdftotext.json")

DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def parse_date(s: str | None) -> date | None:
    if not s:
        return None
    m = DATE_RE.match(str(s))
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def domain(url: str | None) -> str:
    if not url:
        return ""
    try:
        return urlparse(url).netloc.lower()
    except Exception:
        return ""


def classify(act_date: date | None, max_art_date: date | None) -> str:
    if act_date is None or max_art_date is None:
        return "UNKNOWN"
    diff_days = (max_art_date - act_date).days
    if diff_days > 365 or max_art_date >= date(2024, 1, 1) and diff_days > 90:
        return "STALE"
    return "FRESH"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "phase2a-metadata-audit-2026-12-23.md"))
    args = ap.parse_args()

    rows: list[dict] = []
    for path in sorted(glob.glob(PHASE2A_GLOB) + glob.glob(PDFTOTEXT_GLOB)):
        p = pathlib.Path(path)
        try:
            d = json.loads(p.read_text())
        except Exception as e:
            rows.append({"file": p.name, "error": f"parse: {e}"})
            continue
        act = d.get("act") or {}
        arts = d.get("articles") or []
        act_date = parse_date(act.get("effective_date"))
        art_dates = [parse_date(a.get("effective_date")) for a in arts]
        art_dates = [x for x in art_dates if x]
        src_notes = Counter(domain(a.get("source_note")) for a in arts)
        max_art = max(art_dates) if art_dates else None
        min_art = min(art_dates) if art_dates else None
        # statistics.median averages middle values for even-length lists —
        # dates don't support addition, so take the middle element instead.
        median_art = sorted(art_dates)[len(art_dates) // 2] if art_dates else None
        rows.append({
            "file": p.name,
            "act_id": act.get("id") or act.get("slug") or "",
            "act_date": act_date.isoformat() if act_date else "",
            "max_art": max_art.isoformat() if max_art else "",
            "min_art": min_art.isoformat() if min_art else "",
            "median_art": median_art.isoformat() if median_art else "",
            "n_arts": len(arts),
            "official_source": act.get("official_source") or "",
            "src_domains": dict(src_notes),
            "classify": classify(act_date, max_art),
        })

    # Compose markdown report
    lines = [
        "# Phase 2A metadata audit — NZML-071",
        "",
        f"_Generated 2026-12-23 by `scripts/audit_phase2a_metadata.py`. Scanned {len(rows)} files._",
        "",
        "## Verdict table",
        "",
        "| File | Act ID | act.effective_date | median per-art | max per-art | n_arts | Verdict | official_source domain |",
        "|---|---|---|---|---|---:|---|---|",
    ]
    for r in rows:
        if "error" in r:
            lines.append(f"| `{r['file']}` | — | — | — | — | — | ERROR: {r['error']} | — |")
            continue
        src_dom = domain(r["official_source"])
        verdict = r["classify"]
        if src_dom and "zatca.gov.sa" not in src_dom and "boe.gov.sa" not in src_dom and "sdaia.gov.sa" not in src_dom:
            # Non-primary source → flag regardless of date freshness.
            verdict = f"{verdict} / non-primary source"
        lines.append(
            f"| `{r['file']}` | `{r['act_id']}` | {r['act_date'] or '—'} | "
            f"{r['median_art'] or '—'} | {r['max_art'] or '—'} | {r['n_arts']} | "
            f"**{verdict}** | `{src_dom or '—'}` |"
        )

    # Per-file source-domain breakdown
    lines += [
        "",
        "## Per-file article source_note domain breakdown",
        "",
        "If an act's articles cite multiple source domains, likely means a partial re-ingest.",
        "",
    ]
    for r in rows:
        if "error" in r:
            continue
        doms = r["src_domains"]
        if not doms:
            continue
        dom_str = ", ".join(f"{k or '—'}: {v}" for k, v in sorted(doms.items(), key=lambda x: -x[1]))
        lines.append(f"- **{r['act_id']}** ({r['n_arts']} arts): {dom_str}")

    # Summary stats
    stale = [r for r in rows if r.get("classify") == "STALE"]
    unknown = [r for r in rows if r.get("classify") == "UNKNOWN"]
    non_primary = [r for r in rows if r.get("official_source") and domain(r["official_source"]).endswith("gstc.gov.sa")]

    lines += [
        "",
        "## Summary",
        "",
        f"- Total files scanned: **{len(rows)}**",
        f"- STALE (max article date > 1 year after act.effective_date OR ≥2024 article content on ≤2020 act date): **{len(stale)}**",
        f"- UNKNOWN (insufficient dates): **{len(unknown)}**",
        f"- `gstc.gov.sa` as `official_source` (secondary source): **{len(non_primary)}** — these need fresh ZATCA-direct re-ingest",
        "",
        "## Recommended actions per STALE / non-primary file",
        "",
    ]
    for r in rows:
        if r.get("classify") != "STALE" and not (r.get("official_source") and domain(r["official_source"]).endswith("gstc.gov.sa")):
            continue
        src_dom = domain(r.get("official_source") or "")
        verdict = "STALE" if r.get("classify") == "STALE" else "NON-PRIMARY"
        rec = "re-ingest from zatca.gov.sa current consolidated edition"
        if src_dom.endswith("boe.gov.sa"):
            rec = "already BOE; re-check for newer gazette issue"
        lines.append(f"- **{r['act_id']}** ({verdict}, source `{src_dom or '—'}`): {rec}")

    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines))

    # Terse stdout
    print(f"Files scanned: {len(rows)}")
    buckets = Counter(r.get("classify", "ERROR") for r in rows)
    for k, v in buckets.most_common():
        print(f"  {k:10s} {v}")
    print(f"non-primary source (gstc.gov.sa): {len(non_primary)}")
    print(f"Report: {out_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
