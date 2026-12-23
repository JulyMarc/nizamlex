"""NZML-072 — body-diff between BOE Income Tax (`sa-income-tax-law-boe`) and
ZATCA Phase 2A Income Tax (`sa-cit-law`).

Resolves the Fable vs Neon disagreement on Wave 1 strategy by measuring,
article by article, how far the two bodies have drifted. The question is
whether BOE is "stale 2004 enactment" (Neon) or "current consolidation
with stale M/70 integration" (Fable implicit). Hard data trumps opinion.

Output (printed to stdout and written to the given --out path):
  1. Coverage: shared article numbers, BOE-only, ZATCA-only.
  2. Per-article similarity ratio on body_ar after whitespace + tashkil
     normalisation. SequenceMatcher character-level.
  3. For each Neon-flagged article (1, 2, 6, 7, 8, 9, 10, 20, 21, 43, 56,
     66, 67, 80), the normalised Hamming-style delta plus first 200 chars
     of each side so the owner can eyeball.
  4. Histogram bucket counts.
  5. Verdict heuristic:
       - similarity >= 0.98 → "byte-equivalent"
       - 0.90 <= similarity < 0.98 → "minor"
       - 0.75 <= similarity < 0.90 → "substantive edit"
       - < 0.75 → "rewritten / different act-era"

Run: python3 scripts/wave1_cit_body_diff.py --out docs/wave1-cit-body-diff-2026-12-23.md
"""
from __future__ import annotations

import argparse
import difflib
import json
import pathlib
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
BOE_PATH = ROOT / "data" / "extracted" / "boe-income-tax-law.json"
ZAT_PATH = ROOT / "data" / "extracted" / "sa-cit-law.phase2a.json"

# Articles Neon round-2 specifically called "unamended 2004 text" on BOE.
NEON_FLAGGED = [1, 2, 6, 7, 8, 9, 10, 20, 21, 43, 56, 66, 67, 80]

# Arabic diacritics / tashkil + some format marks we strip so whitespace
# noise doesn't dominate the similarity score. We do NOT strip real letters.
TASHKIL_RE = re.compile(r"[ً-ٰٟۖ-ۭـ]")
NBSP_RE = re.compile(r"[   ]")


def normalise(s: str) -> str:
    if not s:
        return ""
    s = TASHKIL_RE.sub("", s)
    s = NBSP_RE.sub(" ", s)
    # Collapse whitespace around Arabic punctuation and generally.
    s = re.sub(r"\s*([.,:;،؛])\s*", r"\1 ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def similarity(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def bucket(r: float) -> str:
    if r >= 0.98:
        return "byte-equivalent"
    if r >= 0.90:
        return "minor"
    if r >= 0.75:
        return "substantive edit"
    return "rewritten / different act-era"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "wave1-cit-body-diff-2026-12-23.md"))
    ap.add_argument("--snippet-chars", type=int, default=240)
    args = ap.parse_args()

    boe = json.loads(BOE_PATH.read_text())
    zat = json.loads(ZAT_PATH.read_text())

    boe_by = {a["number"]: a for a in boe["articles"]}
    zat_by = {a["article_number"]: a for a in zat["articles"] if isinstance(a.get("article_number"), int)}

    shared = sorted(set(boe_by) & set(zat_by))
    boe_only = sorted(set(boe_by) - set(zat_by))
    zat_only = sorted(set(zat_by) - set(boe_by))

    rows = []
    buckets: Counter[str] = Counter()
    for n in shared:
        boe_body = normalise(boe_by[n]["body_ar"])
        zat_body = normalise(zat_by[n]["body_ar"])
        r = similarity(boe_body, zat_body)
        b = bucket(r)
        buckets[b] += 1
        rows.append({
            "n": n,
            "ratio": r,
            "bucket": b,
            "boe_len": len(boe_body),
            "zat_len": len(zat_body),
            "flagged_by_neon": n in NEON_FLAGGED,
        })

    # Markdown report
    lines = [
        "# Wave 1 body-diff — BOE Income Tax vs ZATCA Phase 2A",
        "",
        "_Generated 2026-12-23 by `scripts/wave1_cit_body_diff.py` to resolve NZML-072._",
        "",
        "## Coverage",
        "",
        f"- BOE (`sa-income-tax-law-boe`): **{len(boe_by)} articles** (1..{max(boe_by)})",
        f"- ZATCA (`sa-cit-law`, post-M/70): **{len(zat_by)} articles**",
        f"- **Shared**: {len(shared)} articles",
        f"- **BOE only** (Chapter 10 Natural-Gas Investment Tax, repealed by M/70 of 1439 AH): {boe_only}",
        f"- **ZATCA only**: {zat_only}",
        "",
        "## Bucket distribution (shared articles)",
        "",
        "| Bucket | Count | % of shared |",
        "|---|---:|---:|",
    ]
    for b_name in ("byte-equivalent", "minor", "substantive edit", "rewritten / different act-era"):
        c = buckets.get(b_name, 0)
        pct = 100.0 * c / len(shared) if shared else 0.0
        lines.append(f"| {b_name} | {c} | {pct:.1f}% |")

    lines += [
        "",
        "## Neon-flagged articles",
        "",
        "Neon round-2 claim: these articles carry BOE's unamended 2004 text "
        "while ZATCA has the current consolidation. Numbers below quantify that claim.",
        "",
        "| Art | Ratio | Bucket | BOE chars | ZATCA chars |",
        "|---:|---:|---|---:|---:|",
    ]
    for row in rows:
        if row["flagged_by_neon"]:
            lines.append(
                f"| {row['n']} | {row['ratio']:.3f} | {row['bucket']} | "
                f"{row['boe_len']} | {row['zat_len']} |"
            )

    lines += [
        "",
        "## All articles sorted by similarity (lowest first)",
        "",
        "Articles at the top of this list are where BOE and ZATCA diverge most — "
        "those are the Wave 1 integration cost if we pick the \"graft BOE popups onto ZATCA body\" path.",
        "",
        "| Art | Ratio | Bucket | BOE chars | ZATCA chars | Neon-flagged |",
        "|---:|---:|---|---:|---:|:---:|",
    ]
    for row in sorted(rows, key=lambda r: r["ratio"]):
        mark = "✓" if row["flagged_by_neon"] else ""
        lines.append(
            f"| {row['n']} | {row['ratio']:.3f} | {row['bucket']} | "
            f"{row['boe_len']} | {row['zat_len']} | {mark} |"
        )

    # Snippet comparison for the lowest-similarity articles (bottom 15)
    lines += [
        "",
        "## First 240 chars side-by-side — bottom 15 by similarity",
        "",
    ]
    for row in sorted(rows, key=lambda r: r["ratio"])[:15]:
        n = row["n"]
        lines += [
            f"### Article {n} — ratio {row['ratio']:.3f} — {row['bucket']}",
            "",
            "**BOE:**",
            "",
            "```",
            normalise(boe_by[n]["body_ar"])[: args.snippet_chars] + "…",
            "```",
            "",
            "**ZATCA:**",
            "",
            "```",
            normalise(zat_by[n]["body_ar"])[: args.snippet_chars] + "…",
            "```",
            "",
        ]

    # Verdict heuristic — how much of the Neon claim is supported?
    low_neon = sum(1 for r in rows if r["flagged_by_neon"] and r["ratio"] < 0.90)
    median_neon = sorted([r["ratio"] for r in rows if r["flagged_by_neon"]])
    median_neon = median_neon[len(median_neon) // 2] if median_neon else 0.0
    overall_median = sorted([r["ratio"] for r in rows])
    overall_median = overall_median[len(overall_median) // 2] if overall_median else 0.0

    lines += [
        "## Verdict heuristic",
        "",
        f"- Neon-flagged articles with ratio < 0.90 (substantive edit or worse): **{low_neon} / {len(NEON_FLAGGED)}**",
        f"- Median similarity on Neon-flagged articles: **{median_neon:.3f}**",
        f"- Median similarity across all shared articles: **{overall_median:.3f}**",
        "",
        "If ≥ 8/14 Neon-flagged articles are below 0.90 AND the median gap "
        "between BOE and ZATCA is wider than ~0.05 on Neon-flagged vs overall, "
        "Neon's claim stands and Wave 1 must invert (ZATCA canonical + graft "
        "BOE popups). Otherwise Fable's lighter plan applies.",
        "",
    ]

    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines))

    # Terse stdout summary
    print(f"Shared: {len(shared)} · BOE-only: {len(boe_only)} · ZATCA-only: {len(zat_only)}")
    for b_name in ("byte-equivalent", "minor", "substantive edit", "rewritten / different act-era"):
        print(f"  {b_name:38s} {buckets.get(b_name, 0):3d}")
    print(f"Neon-flagged <0.90 ratio: {low_neon}/{len(NEON_FLAGGED)}")
    print(f"Median ratio — Neon-flagged: {median_neon:.3f}, overall: {overall_median:.3f}")
    print(f"Report: {out_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
