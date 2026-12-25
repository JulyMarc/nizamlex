"""Corpus-wide audit: do all published acts actually contain what we claim?

For every published act (BOE ingested + Phase 2A text-layer + Phase 1 VAT):
- Report claimed identity (ID, title, royal-decree label if available)
- Compare declared article count vs. actual
- Surface structural red flags:
    - article count outside expected range
    - AR body opens with "لأغراض" or ends with "تنشر هذه اللائحة" (IR hallmark) when we claim "law"
    - "نائبنا العام" in final article (pre-1953 archaic — repealed-era)
    - Missing numbers in sequence
    - 0-length AR bodies

Output: one table to stdout + JSON to reports/corpus-mislabel-audit-<date>.json.

This runs read-only; no site/ touch, no publish.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXTRACTED = ROOT / "data" / "extracted"
RAW_BOE = ROOT / "data" / "raw" / "boe"
SOURCES = json.loads((ROOT / "data" / "sources.json").read_text())

# Known expected article counts (external sources: boe.gov.sa, WIPO Lex, MOJ).
# ±2 tolerance; outside -> flag.
EXPECTED_ARTICLES: dict[str, tuple[str, int, str]] = {
    # id: (friendly label, expected count, authoritative source hint)
    "sa-labor-law":           ("Labor Law M/51",          243, "boe + HRSD"),
    "sa-pdpl":                ("PDPL M/19",                43, "SDAIA EN PDF"),
    "sa-bankruptcy-law":      ("Bankruptcy Law M/50",      98, "bankruptcy.gov.sa EN PDF"),
    "sa-vat-law-m113":        ("VAT Law M/113",            53, "ZATCA"),
    "sa-vat-ir":              ("VAT Implementing Regs",    82, "ZATCA (incl annexes)"),
    "sa-cit-law":             ("CIT Law M/1",              69, "ZATCA (69 of 81; some in-force window variation)"),
    "sa-cit-ir":              ("CIT IR",                   75, "ZATCA"),
    "sa-zakat-ir":            ("Zakat IR",                128, "ZATCA"),
    "sa-zakat-decree-m40":    ("Zakat Decree M/40",         3, "ZATCA"),
    "sa-rett-law":            ("RETT Law",                 20, "ZATCA"),
    "sa-rett-ir":             ("RETT IR",                  15, "ZATCA"),
    "sa-excise-law":          ("Excise Law",               30, "ZATCA"),
    "sa-excise-ir":           ("Excise IR",                67, "ZATCA"),
    "sa-einvoicing-reg":      ("E-invoicing Reg",           7, "ZATCA"),
    "sa-einvoicing-res":      ("E-invoicing Resolution",   11, "ZATCA"),
    "sa-gstc-rules":          ("Settlement Committees Rules",                9, "ZATCA/GSTC"),
    "sa-gstc-committee-rules":("Tax Committees Rules",     51, "ZATCA/GSTC"),
    "sa-tp-bylaws":           ("TP Bylaws",                27, "ZATCA"),
    "gcc-vat-agreement":      ("GCC VAT Agreement",        79, "GCC Sec."),
}

# Hallmark patterns indicating a document is NOT a standalone law.
# Broadened 2026-12-23 after missing sa-bankruptcy-law in the first pass:
# that IR opened with "يكون للألفاظ والمصطلحات الواردة في هذه اللائحة"
# (not caught by the old narrow "لأغراض تطبيق النظام" list).
IR_HALLMARK_OPENINGS = [
    "لأغراض تطبيق النظام",                 # "for purpose of applying the Law"
    "لأغراض تطبيق هذه اللائحة",
    "في هذه اللائحة",                      # "in these Regulations" (any form)
    "في هذه اللوائح",
    "في هذا القرار",                       # "in this Resolution"
    "في هذه القواعد",                      # "in these Rules"
    "في هذه التعليمات",                    # "in these Instructions"
    "لأغراض هذه اللائحة",
    "لأغراض تطبيق أحكام النظام",
]
IR_HALLMARK_CLOSINGS = [
    "تنشر هذه اللائحة",                    # "these Regulations shall be published"
    "تنشر اللائحة",
    "تنشر هذه اللوائح",
    "تنشر هذه القواعد",
    "ويعمل بها من تاريخ نشرها",            # IR effective-date clause
]
# Any art 1 that references a *named law* by its royal-decree number
# (e.g. "المرسوم الملكي رقم م/50", "نظام الإفلاس, الصادر بالمرسوم الملكي")
# is almost certainly a subordinate instrument, not a standalone Law.
IR_LAW_REFERENCE_PATTERN = re.compile(
    r"(نظام\s+[^,،]{2,40}.{0,15}الصادر\s+بالمرسوم\s+الملكي"
    r"|المرسوم\s+الملكي\s+رقم\s*\(?\s*م\s*/\s*\d+)"
)
ARCHAIC_REPEALED_MARKERS = [
    "نائبنا العام",                        # "Our Deputy General" (pre-1953)
]


def load_json(p: pathlib.Path) -> dict:
    return json.loads(p.read_text())


def flag_articles(arts: list[dict]) -> dict:
    out: dict = {
        "count": len(arts),
        "ar_empty": 0,
        "ar_median_len": 0,
        "numbers_first": None,
        "numbers_last": None,
        "number_gaps": [],
        "number_dups": [],
        "opens_ir_like": False,
        "closes_ir_like": False,
        "archaic_repealed_markers": False,
        "first_art_ar_snippet": "",
        "last_art_ar_snippet": "",
    }
    if not arts:
        return out
    ar_lens = []
    nums = []
    for a in arts:
        body = (a.get("body_ar") or "").strip()
        ar_lens.append(len(body))
        if not body:
            out["ar_empty"] += 1
        n = a.get("number") or a.get("article_number")
        if isinstance(n, int):
            nums.append(n)
    if ar_lens:
        out["ar_median_len"] = sorted(ar_lens)[len(ar_lens) // 2]
    if nums:
        out["numbers_first"] = nums[0]
        out["numbers_last"] = nums[-1]
        # gaps 1..max
        s = set(nums)
        hi = max(nums)
        gaps = [x for x in range(1, hi + 1) if x not in s]
        out["number_gaps"] = gaps[:20]
        # dups
        seen: dict[int, int] = {}
        for n in nums:
            seen[n] = seen.get(n, 0) + 1
        out["number_dups"] = [n for n, c in seen.items() if c > 1][:20]
    first_body = (arts[0].get("body_ar") or "").strip()
    last_body = (arts[-1].get("body_ar") or "").strip()
    out["first_art_ar_snippet"] = first_body[:120]
    out["last_art_ar_snippet"] = last_body[:120]
    # Any-occurrence match, not startswith — IR markers may appear mid-sentence.
    if any(x in first_body for x in IR_HALLMARK_OPENINGS):
        out["opens_ir_like"] = True
    if any(x in last_body for x in IR_HALLMARK_CLOSINGS):
        out["closes_ir_like"] = True
    if IR_LAW_REFERENCE_PATTERN.search(first_body):
        out["refs_parent_law_in_art1"] = True
    else:
        out["refs_parent_law_in_art1"] = False
    full_corpus = " ".join((a.get("body_ar") or "") for a in arts)
    if any(x in full_corpus for x in ARCHAIC_REPEALED_MARKERS):
        out["archaic_repealed_markers"] = True
    return out


def audit_act(act_id: str, file_path: pathlib.Path) -> dict:
    d = load_json(file_path)
    arts = d.get("articles", [])
    row = {"id": act_id, "file": str(file_path.relative_to(ROOT))}
    row.update(flag_articles(arts))
    # claimed identity
    row["claimed_name"] = d.get("title_en") or d.get("name_en") or ""
    row["claimed_name_ar"] = d.get("title_ar") or d.get("name_ar") or ""

    expected = EXPECTED_ARTICLES.get(act_id)
    if expected:
        label, exp_count, src = expected
        row["expected_count"] = exp_count
        row["expected_source"] = src
        row["expected_label"] = label
        diff = abs(row["count"] - exp_count)
        row["count_within_tolerance"] = diff <= 2
        row["count_delta"] = row["count"] - exp_count
    else:
        row["expected_count"] = None
        row["count_within_tolerance"] = None

    # severity flags — IR hallmarks only flag when the act CLAIMS to be a law
    # (not Implementing Regulations / bylaws / rules / resolution).
    claims_law = not any(
        kw in act_id.lower() for kw in ("-ir", "-reg", "-res", "-rules", "-bylaws", "-decree")
    )
    flags = []
    if claims_law and row["opens_ir_like"]:
        flags.append("OPENS_IR_LIKE")
    if claims_law and row["closes_ir_like"]:
        flags.append("CLOSES_IR_LIKE")
    if claims_law and row.get("refs_parent_law_in_art1"):
        flags.append("ART1_REFS_PARENT_LAW")
    if row["archaic_repealed_markers"]:
        flags.append("ARCHAIC_REPEALED")
    if row["count_within_tolerance"] is False:
        flags.append(f"COUNT_MISMATCH_{row['count_delta']:+d}")
    if row["ar_empty"] > 0:
        flags.append(f"AR_EMPTY_{row['ar_empty']}")
    if row["number_gaps"]:
        flags.append(f"GAPS_{len(row['number_gaps'])}")
    if row["number_dups"]:
        flags.append(f"DUPS_{len(row['number_dups'])}")
    row["flags"] = flags
    row["claims_law"] = claims_law
    return row


def main() -> None:
    results: list[dict] = []

    # BOE-ingested (2 after 2026-12-23 second surgical C: Labor + PDPL).
    boe_files = {
        "sa-labor-law": EXTRACTED / "boe-labor-law.json",
        "sa-pdpl": EXTRACTED / "boe-personal-data-protection.json",
    }
    for aid, p in boe_files.items():
        if p.exists():
            results.append(audit_act(aid, p))

    # Phase 1 VAT law
    vat_p = EXTRACTED / "vat-law-m113.enriched.json"
    if vat_p.exists():
        d = load_json(vat_p)
        row = {"id": "sa-vat-law-m113", "file": str(vat_p.relative_to(ROOT))}
        arts = d.get("articles", []) or d.get("arts", [])
        if isinstance(arts, dict):
            arts = list(arts.values())
        row.update(flag_articles(arts))
        row["claimed_name"] = d.get("name_en") or "VAT Law M/113"
        row["claimed_name_ar"] = d.get("name_ar") or "نظام ضريبة القيمة المضافة"
        exp = EXPECTED_ARTICLES.get("sa-vat-law-m113")
        if exp:
            row["expected_count"] = exp[1]
            row["expected_source"] = exp[2]
            row["expected_label"] = exp[0]
            row["count_delta"] = row["count"] - exp[1]
            row["count_within_tolerance"] = abs(row["count_delta"]) <= 2
        claims_law = True  # VAT law is a law
        flags = []
        if claims_law and row.get("opens_ir_like"): flags.append("OPENS_IR_LIKE")
        if claims_law and row.get("closes_ir_like"): flags.append("CLOSES_IR_LIKE")
        if row.get("archaic_repealed_markers"): flags.append("ARCHAIC_REPEALED")
        if row.get("count_within_tolerance") is False:
            flags.append(f"COUNT_MISMATCH_{row['count_delta']:+d}")
        if row.get("ar_empty", 0) > 0:
            flags.append(f"AR_EMPTY_{row['ar_empty']}")
        row["flags"] = flags
        row["claims_law"] = claims_law
        results.append(row)

    # Phase 2A acts
    for p in sorted(EXTRACTED.glob("*.phase2a.json")):
        if "missing-en" in p.name:
            continue
        d = load_json(p)
        aid = d.get("id") or p.stem.replace(".phase2a", "")
        arts = d.get("articles", [])
        if isinstance(arts, dict):
            arts = list(arts.values())
        row = {"id": aid, "file": str(p.relative_to(ROOT))}
        row.update(flag_articles(arts))
        row["claimed_name"] = d.get("title_en") or d.get("name_en") or ""
        row["claimed_name_ar"] = d.get("title_ar") or d.get("name_ar") or ""
        exp = EXPECTED_ARTICLES.get(aid)
        if exp:
            row["expected_count"] = exp[1]
            row["expected_source"] = exp[2]
            row["expected_label"] = exp[0]
            row["count_delta"] = row["count"] - exp[1]
            row["count_within_tolerance"] = abs(row["count_delta"]) <= 2
        else:
            row["expected_count"] = None
            row["count_within_tolerance"] = None
        claims_law = not any(
            kw in aid.lower() for kw in ("-ir", "-reg", "-res", "-rules", "-bylaws", "-decree")
        )
        flags = []
        if claims_law and row.get("opens_ir_like"): flags.append("OPENS_IR_LIKE")
        if claims_law and row.get("closes_ir_like"): flags.append("CLOSES_IR_LIKE")
        if row.get("archaic_repealed_markers"): flags.append("ARCHAIC_REPEALED")
        if row.get("count_within_tolerance") is False:
            flags.append(f"COUNT_MISMATCH_{row['count_delta']:+d}")
        if row.get("ar_empty", 0) > 0:
            flags.append(f"AR_EMPTY_{row['ar_empty']}")
        if row.get("number_gaps"):
            flags.append(f"GAPS_{len(row['number_gaps'])}")
        if row.get("number_dups"):
            flags.append(f"DUPS_{len(row['number_dups'])}")
        row["flags"] = flags
        row["claims_law"] = claims_law
        results.append(row)

    # Pretty print table
    print(f"{'ID':35} {'count':>6} {'exp':>5} {'Δ':>5}  flags")
    print("-" * 110)
    for r in sorted(results, key=lambda x: x["id"]):
        exp = r.get("expected_count")
        exp_s = str(exp) if exp else "—"
        delta_s = f"{r.get('count_delta'):+d}" if r.get("count_delta") is not None else "—"
        flags_s = ", ".join(r.get("flags") or []) or "clean"
        print(f"{r['id']:35} {r.get('count',0):>6} {exp_s:>5} {delta_s:>5}  {flags_s}")

    # Summary
    print()
    print(f"Total acts audited: {len(results)}")
    dirty = [r for r in results if r.get("flags")]
    print(f"Acts with any flag: {len(dirty)}")
    severe = [r for r in results if any(
        f.startswith(("COUNT_MISMATCH", "OPENS_IR", "CLOSES_IR", "ARCHAIC_REPEALED"))
        for f in (r.get("flags") or [])
    )]
    print(f"Acts with SEVERE flag (mislabel candidate): {len(severe)}")
    for r in severe:
        print(f"  - {r['id']}: {', '.join(r['flags'])}")

    # Write JSON
    out_dir = pathlib.Path.home() / "reports" / "nizamlex-corpus-audit-2026-12-23"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_p = out_dir / "audit.json"
    out_p.write_text(json.dumps({
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "results": results,
    }, ensure_ascii=False, indent=2))
    print(f"\nJSON: {out_p}")


if __name__ == "__main__":
    main()
