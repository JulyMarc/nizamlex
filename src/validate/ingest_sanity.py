"""Fail-closed ingest sanity gate for boe-ingested acts (NZML-061).

Before an extracted boe.gov.sa act can be published through build.py BOE_ACTS,
its identity must be independently cross-checked against data/acts_registry.yaml.
This catches the 2026-12-23 failure mode where the Wave 2 scraper served three
acts under wrong royal-decree labels because it trusted the boe search first hit.

Checks per in_force / quarantined entry (extracted file must exist):
  1. act.royal_decree matches registry (or royal_decree_claimed for quarantined).
  2. act.title_ar contains ALL ar_name_must_contain substrings.
  3. act.title_ar contains NONE of ar_name_must_not_contain substrings.
  4. len(articles) within expected_article_count ± tolerance.
  5. inferred_type (law / ir / historical) matches inferred_type_expected,
     where inference uses opening-article IR hallmarks, closing-article clauses,
     archaic pre-1953 markers, and Article 1 references to a DIFFERENT parent
     royal decree. Each heuristic is pass/fail; the classifier picks the strongest.
  6. Cross-check vs build.py BOE_ACTS:
       - every in_force act must be present (if its file is used by build);
       - every quarantined act MUST NOT be referenced by BOE_ACTS;
       - every planned act MUST NOT be referenced by BOE_ACTS.

Exit codes:
  0 — all registry entries validate consistently (release is clear)
  1 — one or more failures (release blocked)
  2 — unknown structural problem (registry parse, missing file for in_force)

Run: .venv/bin/python3 src/validate/ingest_sanity.py
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from dataclasses import dataclass, field

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
REGISTRY_PATH = ROOT / "data" / "acts_registry.yaml"
EXTRACTED_DIR = ROOT / "data" / "extracted"
BUILD_PATH = ROOT / "src" / "render" / "build.py"

# Arabic heuristics — IR openings (classify Art 1 as an Implementing Regulation).
# Broad set learned during the 2026-12-23 audit: a narrower first-pass regex
# (only `لأغراض تطبيق النظام`) missed the Bankruptcy IR variant.
IR_OPENING_HALLMARKS = [
    "لأغراض تطبيق النظام",
    "لأغراض تطبيق هذه اللائحة",
    "لأغراض تطبيق أحكام النظام",
    "لأغراض هذه اللائحة",
    "في هذه اللائحة",
    "في هذه اللوائح",
    "في هذا القرار",
    "في هذه القواعد",
    "في هذه التعليمات",
    "يكون للألفاظ",
    "تدل الكلمات والعبارات",
]

# IR-side closings — Art N of an IR usually publishes "هذه اللائحة" / "القواعد".
IR_CLOSING_HALLMARKS = [
    "تنشر هذه اللائحة",
    "تنشر اللائحة",
    "تنشر هذه اللوائح",
    "تنشر هذه القواعد",
]

# Law-side closings — the act publishes/effects itself, not a regulation.
LAW_CLOSING_HALLMARKS = [
    "ينشر هذا النظام",
    "يُعمل بالنظام",
    "يعمل بالنظام",
    "يُعمل بهذا النظام",
    "يعمل بهذا النظام",
    "يُعمل به",
]

# Pre-1953 archaic markers — the oath of "Our Deputy General" vanished when
# the office was retired. Appearance on a modern act = repealed historical text.
ARCHAIC_REPEALED_MARKERS = [
    "نائبنا العام",
]

# Article 1 of an IR often cites its parent law's royal decree explicitly.
# If Article 1 of a file CLAIMING to be royal decree X references royal decree
# Y, the file is almost certainly the IR of Y, not the Law of X.
ROYAL_DECREE_IN_ART1_RE = re.compile(
    r"المرسوم\s+الملكي\s+رقم\s*\(?\s*م\s*/\s*(\d+)\s*\)?"
)


@dataclass
class ActCheck:
    act_id: str
    section: str   # "in_force" | "quarantined" | "planned"
    ok: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    inferred_type: str | None = None

    def fail(self, msg: str) -> None:
        self.ok = False
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


def load_registry() -> dict:
    with REGISTRY_PATH.open() as fh:
        reg = yaml.safe_load(fh)
    if reg.get("schema_version") != 1:
        raise RuntimeError(f"Unsupported registry schema_version: {reg.get('schema_version')}")
    for section in ("in_force", "quarantined", "planned", "historical_codes"):
        reg.setdefault(section, {}) or {}
    return reg


def infer_type(articles: list[dict]) -> tuple[str, dict]:
    """Classify an extracted act as law / ir / historical from body hallmarks.

    Returns (type, signals) where `signals` records which heuristics fired. The
    classifier is deliberately precedence-based: archaic marker > IR hallmarks
    > default law. A single body can have mixed signals; the signals dict lets
    the validator explain WHY the classification landed where it did.
    """
    if not articles:
        return "unknown", {}
    art1 = (articles[0].get("body_ar") or "").strip()
    last = (articles[-1].get("body_ar") or "").strip()

    signals = {
        "opens_ir_like": [h for h in IR_OPENING_HALLMARKS if h in art1],
        "closes_ir_like": [h for h in IR_CLOSING_HALLMARKS if h in last],
        "closes_law_like": [h for h in LAW_CLOSING_HALLMARKS if h in last],
        "archaic_marker": [m for m in ARCHAIC_REPEALED_MARKERS if m in last],
        "art1_refs_decree": ROYAL_DECREE_IN_ART1_RE.findall(art1),
    }

    if signals["archaic_marker"]:
        return "historical", signals
    if signals["opens_ir_like"] or signals["closes_ir_like"]:
        return "ir", signals
    if signals["closes_law_like"]:
        return "law", signals
    return "law", signals  # default — but caller should check Art1 cross-RD guard


def _normalize_rd(s: str) -> str:
    """Normalize royal-decree label — strip whitespace, upper-case 'm' prefix."""
    return re.sub(r"\s+", "", s or "").upper().replace("М", "M")


def validate_entry(act_id: str, meta: dict, section: str) -> ActCheck:
    """Run all checks for one registry entry; collect every failure, don't short-circuit."""
    chk = ActCheck(act_id=act_id, section=section)

    # Planned entries: no extracted file, nothing to validate structurally.
    if section == "planned":
        if meta.get("extracted_file"):
            chk.fail(f"[planned] must have no extracted_file; got {meta['extracted_file']!r}")
        if meta.get("boe_viewer_guid"):
            chk.warn(f"[planned] boe_viewer_guid set but entry still planned — promote to in_force once validated")
        return chk

    # Historical codes: like quarantined, but with the publishing path open
    # (NZML-064). Extracted file must exist and must classify as historical;
    # the gate here only validates the fixture — publish is gated on owner
    # adding the act_id to build.py HISTORICAL_CODES separately.
    if section == "historical_codes":
        fname = meta.get("extracted_file")
        if not fname:
            chk.fail(f"[historical_codes] missing extracted_file")
            return chk
        path = EXTRACTED_DIR / fname
        if not path.exists():
            chk.fail(f"[historical_codes] extracted file not found: {path.relative_to(ROOT)}")
            return chk
        data = json.loads(path.read_text())
        inferred, _ = infer_type(data.get("articles", []) or [])
        chk.inferred_type = inferred
        if inferred != meta.get("inferred_type_expected", "historical"):
            chk.fail(
                f"historical_codes inferred_type={inferred} but registry expects "
                f"{meta.get('inferred_type_expected')}"
            )
        return chk

    # in_force and quarantined both have extracted_file — load it.
    fname = meta.get("extracted_file")
    if not fname:
        chk.fail(f"[{section}] missing extracted_file")
        return chk
    path = EXTRACTED_DIR / fname
    if not path.exists():
        chk.fail(f"[{section}] extracted file not found: {path.relative_to(ROOT)}")
        return chk

    data = json.loads(path.read_text())
    act = data.get("act", {}) or {}
    articles = data.get("articles", []) or []
    inferred, signals = infer_type(articles)
    chk.inferred_type = inferred

    # Royal-decree match
    expected_rd = meta.get("royal_decree") or meta.get("royal_decree_claimed")
    if expected_rd and _normalize_rd(act.get("royal_decree", "")) != _normalize_rd(expected_rd):
        chk.fail(
            f"royal_decree mismatch: extracted act.royal_decree="
            f"{act.get('royal_decree')!r}, registry={expected_rd!r}"
        )

    # title_ar must-contain / must-not-contain
    title_ar = act.get("title_ar") or ""
    for sub in meta.get("ar_name_must_contain", []) or []:
        if sub not in title_ar:
            chk.fail(f"title_ar missing required substring: {sub!r} (got {title_ar!r})")
    for sub in meta.get("ar_name_must_not_contain", []) or []:
        if sub in title_ar:
            chk.fail(f"title_ar contains forbidden substring: {sub!r} (got {title_ar!r})")

    # Article count within tolerance (in_force only — quarantined entries by
    # definition have the WRONG count and that's precisely why they're quarantined).
    if section == "in_force":
        expected = meta.get("expected_article_count")
        tol = meta.get("tolerance", 0)
        n = len(articles)
        if expected is not None and abs(n - expected) > tol:
            chk.fail(
                f"article count {n} outside {expected}±{tol} "
                f"(parsed_articles={data.get('_parse_stats', {}).get('parsed_articles')})"
            )

    # (W0.4) Article-sequence completeness gate. Would have caught the Income
    # Tax M/1 case where the parser silently dropped Art 61 (Arabic ordinal
    # with a stray space before و).
    #
    # Rules:
    #   - FAIL if _parse_stats.skipped_unknown_number > max_skipped_unknown
    #     (per-act override; default 0).
    #   - WARN on gaps in the 1..max_number sequence not listed in
    #     allowed_number_gaps (lets us accept legally-repealed ranges once
    #     Phase 2A → BOE migration is formalised).
    if section == "in_force":
        stats = data.get("_parse_stats", {}) or {}
        skipped = stats.get("skipped_unknown_number", 0)
        max_skipped = meta.get("max_skipped_unknown", 0)
        if skipped > max_skipped:
            chk.fail(
                f"parser skipped {skipped} article heading(s); "
                f"max_skipped_unknown={max_skipped}. Fix the parser or raise "
                "the per-act tolerance with a documented note."
            )
        # Sequence gap check — numeric article numbers only; bis/suffixed
        # articles are tracked once we add parser support.
        nums = sorted({a.get("number") for a in articles if isinstance(a.get("number"), int)})
        allowed_gaps = {tuple(g) for g in meta.get("allowed_number_gaps", []) or []}
        allowed_set: set[int] = set()
        for a, b in allowed_gaps:
            allowed_set.update(range(a, b + 1))
        if nums:
            missing = [i for i in range(nums[0], nums[-1] + 1) if i not in nums and i not in allowed_set]
            if missing:
                compact = (
                    ",".join(str(x) for x in missing) if len(missing) <= 10
                    else f"{missing[0]}..{missing[-1]} ({len(missing)} total)"
                )
                chk.warn(
                    f"article-number gap(s) in 1..{nums[-1]}: [{compact}]. "
                    "Add to allowed_number_gaps if these are legally repealed "
                    "ranges; otherwise investigate parser or source."
                )

    # inferred_type sanity
    expected_type = meta.get("inferred_type_expected")
    if expected_type and inferred != expected_type:
        chk.fail(
            f"inferred_type={inferred} but registry expects {expected_type}. "
            f"Signals: opens_ir={len(signals['opens_ir_like'])}, "
            f"closes_ir={len(signals['closes_ir_like'])}, "
            f"closes_law={len(signals['closes_law_like'])}, "
            f"archaic={signals['archaic_marker']}, "
            f"art1_refs_decree={signals['art1_refs_decree']}"
        )

    # Art 1 cross-RD guard for in_force LAWS only. If Article 1 of a Law
    # references a royal-decree number that is NOT the act's own decree, the
    # file is almost certainly an IR citing its parent — a classic mislabel.
    if section == "in_force" and expected_type == "law":
        refs = signals["art1_refs_decree"]
        own_rd_num = re.search(r"\d+", act.get("royal_decree", "") or "")
        if own_rd_num and refs and all(r != own_rd_num.group() for r in refs):
            chk.fail(
                f"Article 1 references royal-decree number(s) {refs} that differ "
                f"from this act's own {act.get('royal_decree')!r} — likely an IR mislabel."
            )

    # Quarantined entries must stay quarantined — classifier must confirm the
    # mismatch is still real. If a quarantined file somehow starts looking like
    # a legitimate Law, we want to know before anyone promotes it.
    if section == "quarantined" and expected_type in ("ir", "historical"):
        if inferred == "law":
            chk.fail(
                f"quarantined act now classifies as 'law' — manual review required "
                f"before unquarantining. Signals: {signals}"
            )

    return chk


def discover_build_act_ids() -> set[str]:
    """Parse build.py BOE_ACTS without importing it (build.py is heavy and
    has side effects at import)."""
    src = BUILD_PATH.read_text()
    m = re.search(r"BOE_ACTS\s*=\s*\{(.*?)\n\}", src, re.DOTALL)
    if not m:
        return set()
    body = m.group(1)
    # Match only act_ids at the top level of the dict (4-space indent), not
    # the inner "file"/"group"/"slug" keys of each entry.
    return set(re.findall(r'^\s{4}"([a-z0-9][a-z0-9\-]*)"\s*:', body, re.MULTILINE))


def cross_check_build(reg: dict, build_ids: set[str]) -> list[str]:
    """Verify BOE_ACTS references only in_force registry entries."""
    errors: list[str] = []
    in_force_ids = set((reg.get("in_force") or {}).keys())
    quarantined_ids = set((reg.get("quarantined") or {}).keys())
    planned_ids = set((reg.get("planned") or {}).keys())

    historical_ids = set((reg.get("historical_codes") or {}).keys())

    unknown = build_ids - in_force_ids
    if unknown:
        errors.append(
            f"build.py BOE_ACTS references act_ids not in registry.in_force: {sorted(unknown)}"
        )
    # Any quarantined/planned id must NOT leak into BOE_ACTS.
    leaked_q = build_ids & quarantined_ids
    if leaked_q:
        errors.append(f"build.py BOE_ACTS references quarantined act_ids: {sorted(leaked_q)}")
    leaked_p = build_ids & planned_ids
    if leaked_p:
        errors.append(f"build.py BOE_ACTS references planned act_ids: {sorted(leaked_p)}")
    # Historical codes publish through HISTORICAL_CODES, not BOE_ACTS.
    leaked_h = build_ids & historical_ids
    if leaked_h:
        errors.append(
            f"build.py BOE_ACTS references historical_codes act_ids (use HISTORICAL_CODES instead): {sorted(leaked_h)}"
        )
    return errors


def main() -> int:
    try:
        reg = load_registry()
    except Exception as e:
        print(f"ERROR: failed to load registry: {e}")
        return 2

    all_checks: list[ActCheck] = []
    for section in ("in_force", "quarantined", "planned", "historical_codes"):
        for act_id, meta in (reg.get(section) or {}).items():
            all_checks.append(validate_entry(act_id, meta or {}, section))

    try:
        build_ids = discover_build_act_ids()
    except Exception as e:
        print(f"ERROR: failed to parse build.py BOE_ACTS: {e}")
        return 2
    cross_errors = cross_check_build(reg, build_ids)

    # Report
    print("=" * 70)
    print(f"Ingest sanity gate · registry: {REGISTRY_PATH.relative_to(ROOT)}")
    print(f"build.py BOE_ACTS: {sorted(build_ids)}")
    print("=" * 70)

    n_fail = 0
    for chk in all_checks:
        tag = "PASS" if chk.ok else "FAIL"
        extras = f" (inferred={chk.inferred_type})" if chk.inferred_type else ""
        print(f"[{tag}] {chk.section:11s} {chk.act_id}{extras}")
        for e in chk.errors:
            print(f"       ERROR: {e}")
        for w in chk.warnings:
            print(f"       WARN:  {w}")
        if not chk.ok:
            n_fail += 1

    print("-" * 70)
    if cross_errors:
        print("[FAIL] cross-check build.py BOE_ACTS ↔ registry")
        for e in cross_errors:
            print(f"       ERROR: {e}")
        n_fail += 1
    else:
        print("[PASS] cross-check build.py BOE_ACTS ↔ registry")

    print("-" * 70)
    total = len(all_checks) + 1
    print(f"Summary: {total - n_fail}/{total} checks passed.")
    if n_fail:
        print("GATE BLOCKED — fix the FAILs before shipping.")
        return 1
    print("GATE CLEAR.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
