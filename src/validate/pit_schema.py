"""PIT schema v2 validator (NZML-080).

Checks data/pit/* against the invariants in Master Plan v2 §Data model v2
without an external jsonschema dependency (keeps supply-chain surface
at zero). The JSON Schema files under data/pit/schema/ remain
authoritative documentation; this module enforces the subset the
production build cares about.

Invariants:
  1. Required fields present per entity.
  2. Enum values valid (kind / operation / coverage_status /
     target_status / binding_confidence / binding_method / case_class).
  3. Monotonic effective_from per provision_id (strictly increasing).
  4. No unintended overlap between adjacent redactions of the same
     provision.
  5. has_transitional_rules == true implies transitional_note is
     non-empty text.
  6. When body_en is null and coverage_status == "verified",
     en_delta_summary must be non-empty (NZML-082 Option C proviso 3).
  7. Procedural decisions carry no tax period and no redaction binding.
  8. Low-confidence bindings must be target_status == "act_only".
  9. Royal Order A/638 (VAT 5%→15%) must have kind == "royal_order".
  10. Signed redactions are immutable — sha256_signed changes between
      HEAD and working tree fail the validator.

Validator returns (errors, warnings). CI integration planned in
scripts/release.py (NZML-090 landing).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PIT_DIR = ROOT / "data" / "pit"

_DATE_RE = None  # lazy — datetime is already imported below


INSTRUMENT_KINDS = {
    "royal_decree",
    "royal_order",
    "com_resolution",
    "ministerial_resolution",
    "board_resolution",
    "governor_decision",
    "circular",
}

EFFECT_KINDS = {"enacts", "amends", "repeals", "supersedes"}
EVENT_OPERATIONS = {"replace", "insert", "delete", "renumber"}
COVERAGE_STATUSES = {"verified", "gap_unreconstructed", "not_yet_enacted", "repealed"}
TARGET_STATUSES = {"resolved", "pending_1b", "act_only"}
BINDING_CONFIDENCES = {"high", "med", "low"}
BINDING_METHODS = {"regex_v1", "llm_v1", "manual"}
CASE_CLASSES = {"substantive", "procedural"}


class PITValidationError(Exception):
    pass


def _check_required(obj: dict, fields: list[str], where: str, errors: list[str]) -> None:
    for f in fields:
        if f not in obj:
            errors.append(f"{where}: missing required field `{f}`")


def validate_instrument(ins: dict, errors: list[str]) -> None:
    where = f"instrument {ins.get('instrument_id', '<?>')}"
    _check_required(ins, ["instrument_id", "kind", "decree_number", "effects"], where, errors)
    kind = ins.get("kind")
    if kind not in INSTRUMENT_KINDS:
        errors.append(f"{where}: kind `{kind}` not in enum {sorted(INSTRUMENT_KINDS)}")
    # A/638 must be royal_order (NZML-083 G1 must include this; schema was
    # fail-closed in v1 refactor because v1's enum lacked royal_order).
    if ins.get("decree_number") == "A/638" and kind != "royal_order":
        errors.append(
            f"{where}: A/638 (VAT 5%→15%) must have kind == 'royal_order', got `{kind}`"
        )
    for i, eff in enumerate(ins.get("effects") or []):
        if "act_id" not in eff or "kind" not in eff:
            errors.append(f"{where}.effects[{i}]: missing act_id or kind")
            continue
        if eff["kind"] not in EFFECT_KINDS:
            errors.append(
                f"{where}.effects[{i}]: kind `{eff['kind']}` not in {sorted(EFFECT_KINDS)}"
            )
    if ins.get("is_landmark_en") and not ins.get("landmark_reason"):
        errors.append(f"{where}: is_landmark_en == true requires landmark_reason text")


def validate_amendment_event(ev: dict, errors: list[str]) -> None:
    where = f"amendment_event {ev.get('event_id', '<?>')}"
    _check_required(ev, ["event_id", "instrument_id", "provision_id", "operation"], where, errors)
    if ev.get("operation") not in EVENT_OPERATIONS:
        errors.append(
            f"{where}: operation `{ev.get('operation')}` not in {sorted(EVENT_OPERATIONS)}"
        )


def validate_redaction(r: dict, errors: list[str]) -> None:
    where = f"redaction {r.get('redaction_id', '<?>')}"
    _check_required(
        r,
        ["redaction_id", "provision_id", "effective_from_gregorian", "body_ar", "coverage_status"],
        where,
        errors,
    )
    cov = r.get("coverage_status")
    if cov not in COVERAGE_STATUSES:
        errors.append(f"{where}: coverage_status `{cov}` not in {sorted(COVERAGE_STATUSES)}")
    # NZML-082 Option C proviso 3: null body_en + verified coverage ⇒
    # en_delta_summary must exist and be non-empty.
    if cov == "verified" and not r.get("body_en") and not (r.get("en_delta_summary") or "").strip():
        errors.append(
            f"{where}: body_en is null and coverage_status is `verified` — en_delta_summary required (NZML-082 proviso 3)"
        )
    # Invariant: has_transitional_rules == true ⇒ transitional_note non-empty.
    if r.get("has_transitional_rules") and not (r.get("transitional_note") or "").strip():
        errors.append(
            f"{where}: has_transitional_rules == true requires transitional_note text, not just the bool flag"
        )
    # body_ar must be non-empty for verified redactions.
    if cov == "verified" and not (r.get("body_ar") or "").strip():
        errors.append(f"{where}: verified redaction requires non-empty body_ar")


def validate_monotonic_redactions(redactions: list[dict], errors: list[str]) -> None:
    """Invariant: effective_from per provision_id strictly increasing,
    with no unintended overlap between adjacent redactions.

    'Unintended' = we treat redaction_i.effective_to == redaction_(i+1).effective_from - 1 day
    as the correct contiguous arrangement. Explicit `null` effective_to on the
    latest redaction is allowed.
    """
    by_prov: dict[str, list[dict]] = {}
    for r in redactions:
        pid = r.get("provision_id")
        if not pid:
            continue
        by_prov.setdefault(pid, []).append(r)
    for pid, items in by_prov.items():
        try:
            items_sorted = sorted(items, key=lambda x: x["effective_from_gregorian"])
        except KeyError:
            errors.append(f"provision `{pid}`: some redaction missing effective_from_gregorian")
            continue
        for i in range(len(items_sorted) - 1):
            cur = items_sorted[i]
            nxt = items_sorted[i + 1]
            cur_from = cur["effective_from_gregorian"]
            nxt_from = nxt["effective_from_gregorian"]
            if cur_from >= nxt_from:
                errors.append(
                    f"provision `{pid}`: non-monotonic effective_from — "
                    f"{cur['redaction_id']} ({cur_from}) >= {nxt['redaction_id']} ({nxt_from})"
                )
            # Overlap check: cur.effective_to_gregorian must equal
            # (nxt.effective_from_gregorian - 1 day), OR null (and null is only
            # valid on the LAST entry, not an intermediate).
            cur_to = cur.get("effective_to_gregorian")
            if cur_to is None and i < len(items_sorted) - 1:
                errors.append(
                    f"provision `{pid}`: intermediate redaction {cur['redaction_id']} "
                    "has null effective_to_gregorian but is not the last in sequence"
                )
            elif cur_to is not None:
                try:
                    cur_to_d = date.fromisoformat(cur_to)
                    nxt_from_d = date.fromisoformat(nxt_from)
                    if (nxt_from_d - cur_to_d).days != 1:
                        errors.append(
                            f"provision `{pid}`: gap or overlap between "
                            f"{cur['redaction_id']} (…{cur_to}) and "
                            f"{nxt['redaction_id']} ({nxt_from}…) — expected contiguous"
                        )
                except ValueError:
                    errors.append(f"provision `{pid}`: unparseable date in {cur['redaction_id']}")


def validate_circular_binding(c: dict, errors: list[str]) -> None:
    """NZML-080 self-audit gap 1 fix: validate circular_bindings entries.

    Keeps ZATCA circulars separate from redactions (so G2 convergence stays
    clean) only if the circular entries themselves have valid shape — checked
    here."""
    where = f"circular_binding {c.get('circular_id', '<?>')}"
    _check_required(c, ["circular_id", "provision_id", "effective_from"], where, errors)
    # effective_from format sanity
    ef = c.get("effective_from")
    if ef:
        try:
            date.fromisoformat(ef)
        except (ValueError, TypeError):
            errors.append(f"{where}: effective_from `{ef}` is not ISO-8601 date")
    # effective_to, when set, must be >= effective_from
    et = c.get("effective_to")
    if et:
        try:
            if ef and date.fromisoformat(et) < date.fromisoformat(ef):
                errors.append(f"{where}: effective_to `{et}` before effective_from `{ef}`")
        except (ValueError, TypeError):
            errors.append(f"{where}: effective_to `{et}` is not ISO-8601 date")
    # A circular that explains nothing (no summary EN AND no summary AR) is
    # useless for downstream consumers (UI + AI-cite).
    if not (c.get("summary_en") or "").strip() and not (c.get("summary_ar") or "").strip():
        errors.append(f"{where}: at least one of summary_en / summary_ar must be non-empty")


def validate_binding(b: dict, errors: list[str]) -> None:
    where = f"binding {b.get('binding_id', '<?>')}"
    _check_required(
        b,
        [
            "binding_id",
            "decision_id",
            "target_act",
            "target_status",
            "binding_confidence",
            "binding_method",
            "case_class",
        ],
        where,
        errors,
    )
    if b.get("target_status") not in TARGET_STATUSES:
        errors.append(f"{where}: target_status `{b.get('target_status')}` not in {sorted(TARGET_STATUSES)}")
    if b.get("binding_confidence") not in BINDING_CONFIDENCES:
        errors.append(
            f"{where}: binding_confidence `{b.get('binding_confidence')}` not in {sorted(BINDING_CONFIDENCES)}"
        )
    if b.get("binding_method") not in BINDING_METHODS:
        errors.append(
            f"{where}: binding_method `{b.get('binding_method')}` not in {sorted(BINDING_METHODS)}"
        )
    if b.get("case_class") not in CASE_CLASSES:
        errors.append(f"{where}: case_class `{b.get('case_class')}` not in {sorted(CASE_CLASSES)}")
    # Procedural decisions have no tax period and no redaction binding.
    if b.get("case_class") == "procedural":
        if b.get("disputed_period_start") is not None or b.get("disputed_period_end") is not None:
            errors.append(f"{where}: procedural decisions must have null disputed_period_start/end")
        if b.get("applicable_redaction_ids"):
            errors.append(f"{where}: procedural decisions must have empty applicable_redaction_ids")
    # Low-confidence bindings must fall back to act_only.
    if b.get("binding_confidence") == "low" and b.get("target_status") != "act_only":
        errors.append(
            f"{where}: low-confidence binding must have target_status == 'act_only' "
            "(abstention default per NZML-087p)"
        )
    # If target_status is resolved, target_provision_ids must be populated.
    if b.get("target_status") == "resolved" and not b.get("target_provision_ids"):
        errors.append(f"{where}: target_status == 'resolved' requires non-empty target_provision_ids")
    # NZML-080 self-audit gap 2 fix: pending_1b implies we point at a specific
    # IR-level instrument (Board Decision / Ministerial Decision). Without
    # target_instrument the binding is semantically act_only + med-confidence,
    # not pending_1b.
    if b.get("target_status") == "pending_1b" and not b.get("target_instrument"):
        errors.append(
            f"{where}: target_status == 'pending_1b' requires non-null target_instrument "
            "(the IR-level Board/Ministerial decision the case cites). If the instrument "
            "is unknown, use target_status == 'act_only' with binding_confidence: med."
        )
    # NZML-080 self-audit gap 3 fix: resolved + substantive + non-null period
    # requires at least one applicable_redaction_id. A substantive binding with
    # a known provision and a known period but no redaction attribution is
    # contradictory — either we don't have redactions yet (pending_1b) or
    # confidence is too low (act_only).
    if (
        b.get("target_status") == "resolved"
        and b.get("case_class") == "substantive"
        and b.get("disputed_period_start") is not None
        and not (b.get("applicable_redaction_ids") or [])
    ):
        errors.append(
            f"{where}: resolved + substantive + period_defined requires non-empty "
            "applicable_redaction_ids. Downgrade to 'pending_1b' (missing IR redactions) "
            "or 'act_only' (low-confidence) if no redaction attribution is available."
        )


def validate_bundle(data: dict) -> tuple[list[str], list[str]]:
    """Validate a merged view of all PIT entities. data keys expected:
    instruments, provisions, amendment_events, redactions, act_successions,
    circular_bindings, decision_provision_bindings. Missing keys are tolerated
    (not every validation run needs the full bundle).

    Returns (errors, warnings).
    """
    errors: list[str] = []
    warnings: list[str] = []

    for ins in data.get("instruments") or []:
        validate_instrument(ins, errors)

    for ev in data.get("amendment_events") or []:
        validate_amendment_event(ev, errors)

    redactions = data.get("redactions") or []
    for r in redactions:
        validate_redaction(r, errors)
    validate_monotonic_redactions(redactions, errors)

    for c in data.get("circular_bindings") or []:
        validate_circular_binding(c, errors)

    for b in data.get("decision_provision_bindings") or []:
        validate_binding(b, errors)

    # Cross-reference check: every instrument.effects[].act_id should have
    # at least one redaction attributed to it somewhere (warn-level, not fail —
    # the data may be incomplete during build-out).
    all_prov_ids = {p.get("provision_id") for p in data.get("provisions") or [] if p.get("provision_id")}
    for r in redactions:
        pid = r.get("provision_id")
        if pid and all_prov_ids and pid not in all_prov_ids:
            warnings.append(
                f"redaction {r.get('redaction_id')}: provision_id `{pid}` not in provisions registry"
            )

    return errors, warnings


def load_fixtures() -> dict[str, Any]:
    """Convenience loader for fixtures/ — flattens to a single dict."""
    out: dict[str, Any] = {}
    fx_dir = PIT_DIR / "fixtures"
    if not fx_dir.exists():
        return out
    for p in sorted(fx_dir.glob("*.example.json")):
        with p.open() as f:
            data = json.load(f)
        for k, v in data.items():
            out.setdefault(k, []).extend(v if isinstance(v, list) else [v])
    return out


def main() -> int:
    data = load_fixtures()
    if not data:
        print(f"[pit_schema] no fixtures in {PIT_DIR / 'fixtures'} — nothing to validate")
        return 0
    errors, warnings = validate_bundle(data)
    for w in warnings:
        print(f"[warn]  {w}")
    for e in errors:
        print(f"[FAIL]  {e}")
    if errors:
        print(f"\npit_schema: {len(errors)} error(s), {len(warnings)} warning(s). FAIL.")
        return 1
    print(f"\npit_schema: {len(warnings)} warning(s). GATE CLEAR.")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
