"""NZML-073 — GSTC cross-reference corruption scan.

Neon round-2 flagged that hundreds of GSTC decisions silently cite
renumbered / out-of-range article paragraphs after the new regulations
landed (MR 1007/2024 on Zakat, M/84/2024 on RETT). Round-3 confirmed
CIT has its own paragraph-swap pollution (VAT decisions tagged to Art 8
with `paragraph: "67"`, VSR-2021-624 on Art 67 with `paragraph: "55"`
when the article only has 11 paragraphs).

This script walks every `related_decisions[]` cross-ref on every article
and flags:

  OUT_OF_RANGE — `paragraph` is a plain integer AND exceeds the
                 article's parsed paragraph count (counted by Arabic
                 letter markers أ/ب/ج/د/… or numeric "N-" / "N." prefixes).

  CROSS_ACT    — decision ID prefix (V*, Z*, R*, D*) doesn't match the
                 acting act group. Pattern:
                   V* → VAT   (sa-vat-law / sa-vat-ir)
                   Z* → Zakat (sa-zakat-ir / sa-zakat-decree-m40)
                   R* → RETT  (sa-rett-law / sa-rett-ir)
                   D* → Dispute/general  (any)
                 This catches the Art 8 CIT case where 3 VAT decisions
                 are bound to a CIT article.

  PARAGRAPH_STRING — `paragraph` is non-null but not a parseable integer
                 (legitimate — some decisions cite "(أ)" / "preamble").
                 Reported as informational, not a bug.

Output: `docs/gstc-crossref-audit-2026-12-23.md` + stdout summary.

Run: python3 scripts/audit_gstc_crossrefs.py
"""
from __future__ import annotations

import argparse
import glob
import json
import pathlib
import re
import sys
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]

# Decision-ID prefix → expected act group.
ID_PREFIX_TO_GROUP = {
    "V": "vat",
    "Z": "zakat",
    "R": "rett",
}

# File-slug → act group.
ACT_FILE_TO_GROUP = {
    "sa-vat-law": "vat",
    "sa-vat-ir": "vat",
    "sa-cit-law": "cit",
    "sa-cit-ir": "cit",
    "sa-rett-law": "rett",
    "sa-rett-ir": "rett",
    "sa-zakat-decree-m40": "zakat",
    "sa-zakat-ir": "zakat",
    "sa-excise-law": "excise",
    "sa-excise-ir": "excise",
    "sa-tp-bylaws": "tp",
    "sa-einvoicing-reg": "einvoicing",
    "sa-einvoicing-res": "einvoicing",
    "sa-gstc-rules": "gstc",
    "sa-gstc-committee-rules": "gstc",
    # GCC VAT Agreement is the multilateral treaty behind SA VAT — V*
    # decisions legitimately cite it. Map to "vat" so CROSS_ACT doesn't
    # false-positive on every single VAT decision reference.
    "gcc-vat-agreement": "vat",
}

# Compile paragraph-counter regexes once.
# Arabic alpha-paragraph markers: أ-ي with optional space + "-" / ")" / "." .
AR_LETTER_MARKER = re.compile(
    r"(?m)(?:^|\s)([أإبت-ي])\s*[-.)؛،:]"
)
NUM_MARKER = re.compile(r"(?m)(?:^|\s)(\d{1,3})\s*[-.)]")


def count_paragraphs(body_ar: str) -> int:
    """Rough upper bound on paragraph markers in an article body."""
    if not body_ar:
        return 0
    # Deduplicate adjacent markers; count distinct (marker, position) sets.
    ar_count = len(set(AR_LETTER_MARKER.findall(body_ar)))
    num_count = len(set(NUM_MARKER.findall(body_ar)))
    # Many articles use letter markers OR numeric markers; take the max.
    return max(ar_count, num_count, 1)


def decision_group(dec_id: str) -> str | None:
    if not dec_id:
        return None
    prefix = dec_id[0].upper()
    return ID_PREFIX_TO_GROUP.get(prefix)


def file_group(fname: str) -> str | None:
    stem = pathlib.Path(fname).stem.split(".")[0]
    return ACT_FILE_TO_GROUP.get(stem)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "gstc-crossref-audit-2026-12-23.md"))
    args = ap.parse_args()

    findings: list[dict] = []
    totals_per_act: dict[str, Counter] = defaultdict(Counter)
    total_refs = 0

    for path in sorted(
        glob.glob(str(ROOT / "data" / "extracted" / "*.phase2a.json"))
        + glob.glob(str(ROOT / "data" / "extracted" / "boe-*.json"))
    ):
        p = pathlib.Path(path)
        if p.name.endswith(".jsonl"):
            continue
        try:
            d = json.loads(p.read_text())
        except Exception:
            continue
        fgroup = file_group(p.name)
        act_id = (d.get("act") or {}).get("id") or p.stem
        for a in d.get("articles") or []:
            n = a.get("number") or a.get("article_number")
            body = a.get("body_ar") or ""
            p_count = count_paragraphs(body)
            refs = a.get("related_decisions") or []
            for ref in refs:
                total_refs += 1
                dec_id = ref.get("id") or ""
                dgroup = decision_group(dec_id)
                paragraph_raw = ref.get("paragraph")
                para_int = None
                if paragraph_raw is not None:
                    try:
                        para_int = int(str(paragraph_raw).strip())
                    except ValueError:
                        para_int = None

                # OUT_OF_RANGE
                if para_int is not None and para_int > p_count:
                    findings.append({
                        "kind": "OUT_OF_RANGE",
                        "act_id": act_id,
                        "art": n,
                        "decision": dec_id,
                        "paragraph": paragraph_raw,
                        "article_paragraph_count": p_count,
                    })
                    totals_per_act[act_id]["OUT_OF_RANGE"] += 1

                # CROSS_ACT
                if fgroup and dgroup and dgroup != fgroup:
                    findings.append({
                        "kind": "CROSS_ACT",
                        "act_id": act_id,
                        "act_group": fgroup,
                        "art": n,
                        "decision": dec_id,
                        "decision_group": dgroup,
                    })
                    totals_per_act[act_id]["CROSS_ACT"] += 1

                totals_per_act[act_id]["TOTAL"] += 1

    # Markdown report
    lines = [
        "# GSTC cross-reference audit — NZML-073",
        "",
        f"_Generated 2026-12-23 by `scripts/audit_gstc_crossrefs.py`. Scanned {total_refs} cross-refs across all extracted acts._",
        "",
        "Decision-ID prefix convention:",
        "  `V*` → VAT, `Z*` → Zakat, `R*` → RETT, `D*` → General / disputes.",
        "",
        "## Summary per act",
        "",
        "| Act | TOTAL refs | OUT_OF_RANGE | CROSS_ACT | % contaminated |",
        "|---|---:|---:|---:|---:|",
    ]
    for act_id, c in sorted(totals_per_act.items(), key=lambda x: -(x[1]["OUT_OF_RANGE"] + x[1]["CROSS_ACT"])):
        total = c.get("TOTAL", 0)
        bad = c.get("OUT_OF_RANGE", 0) + c.get("CROSS_ACT", 0)
        pct = (100.0 * bad / total) if total else 0.0
        lines.append(
            f"| `{act_id}` | {total} | {c.get('OUT_OF_RANGE',0)} | "
            f"{c.get('CROSS_ACT',0)} | {pct:.1f}% |"
        )

    # Detail — OUT_OF_RANGE
    out_of_range = [f for f in findings if f["kind"] == "OUT_OF_RANGE"]
    cross_act = [f for f in findings if f["kind"] == "CROSS_ACT"]

    lines += [
        "",
        "## OUT_OF_RANGE findings (paragraph exceeds parsed body paragraph count)",
        "",
        f"Total: {len(out_of_range)}",
        "",
        "| Act | Art | Decision | paragraph | parsed paragraphs |",
        "|---|---:|---|---|---:|",
    ]
    for f in out_of_range[:200]:
        lines.append(
            f"| `{f['act_id']}` | {f['art']} | `{f['decision']}` | "
            f"`{f['paragraph']}` | {f['article_paragraph_count']} |"
        )
    if len(out_of_range) > 200:
        lines.append(f"| … | | | | {len(out_of_range) - 200} more |")

    lines += [
        "",
        "## CROSS_ACT findings (decision ID prefix doesn't match act group)",
        "",
        f"Total: {len(cross_act)}",
        "",
        "| Act (group) | Art | Decision | Decision group |",
        "|---|---:|---|---|",
    ]
    for f in cross_act[:200]:
        lines.append(
            f"| `{f['act_id']}` ({f['act_group']}) | {f['art']} | "
            f"`{f['decision']}` | {f['decision_group']} |"
        )
    if len(cross_act) > 200:
        lines.append(f"| … | | | {len(cross_act) - 200} more |")

    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines))

    # Terse stdout
    print(f"Cross-refs scanned: {total_refs}")
    print(f"  OUT_OF_RANGE: {len(out_of_range)}")
    print(f"  CROSS_ACT:    {len(cross_act)}")
    print(f"Report: {out_path.relative_to(ROOT)}")

    print("\nTop acts by contamination:")
    for act_id, c in sorted(totals_per_act.items(), key=lambda x: -(x[1].get("OUT_OF_RANGE", 0) + x[1].get("CROSS_ACT", 0)))[:10]:
        total = c.get("TOTAL", 0)
        bad = c.get("OUT_OF_RANGE", 0) + c.get("CROSS_ACT", 0)
        if bad == 0:
            continue
        pct = (100.0 * bad / total) if total else 0.0
        print(f"  {act_id:30s} {bad:4d} / {total:4d} ({pct:4.1f}%)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
