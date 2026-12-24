"""Point-in-Time viewer renderer (NZML-079 refactor step 8 stub; NZML-090 target).

Planned contents for NZML-090 (Pathfinder 1a VAT Law M/113):
  - render_pit_act_page(act_id, lang) — latest redaction consolidated HTML
    (SEO surface) + static HTML changelog + static `<link rel="alternate">`
    to same-origin `/data/pit/<act>/<provision>.json` and `.md` twins.
  - render_pit_article_page(provision_id, lang) — latest redaction's text,
    full EN/AR pair where `body_en` present per NZML-082 Option C, plus
    date-picker JS loading PIT JSON bundle from R2 (CORS-free; R2 bucket
    `nizamlex-pit` provisioned per NZML-078).
  - render_pit_diff_fragment(prev_redaction_id, next_redaction_id, lang) —
    word-level diff (red/green tokens; emphasize numbers / dates /
    percentages / decree-numbers / Arabic negations) consumed by
    client-side JS; no server round-trip.
  - gap_banner(start_date, end_date, instrument_id, lang) — abstention
    banner for unverified intervals per Master Plan v2 §6 G-protocol.
  - transitional_note_banner(redaction, lang) — Warning for redactions
    with `has_transitional_rules: true`.
  - en_delta_summary rendering for historical redactions with
    body_en == null (per NZML-082 Option C + UI-asymmetry banner proviso).

NZML-081 build-time hash gate — IMPLEMENTED NOW (design §11.3). The
renderer stays a stub until NZML-090 but the gate is self-sufficient:
`pit_build_gate(pit_dir)` → exits 7 on any signature verification
failure OR dangling source_amendment_event_id FK. Called by any build
step that touches PIT output.

Stays a stub until NZML-079 final build.py reduction ships (this file),
NZML-080 schema finalized (data/pit/ layout), NZML-081 G6 review tool
captures first signed redaction, and NZML-083-088 produce the VAT Law
pathfinder corpus.

NOT invoked by main() yet — router.py dispatch picks pit_viewer only
for acts carrying `pit_ready: true` in their registry entry.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_THIS = Path(__file__).resolve()
_REPO = _THIS.parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from src.pit.signing import (  # noqa: E402
    signature_mismatch_reason,
    verify_signature,
)

EXIT_SIG_FAILURE = 7
"""Hard failure code reserved for build-time hash gate. Any non-zero
build step calling this module must propagate it unchanged so release.py
exits 7 and CI blocks the deploy."""


class _GateFailure(Exception):
    """Raised by iteration helpers on unreadable/unparseable inputs so
    the gate exits 7 instead of silently continuing (N7 fix)."""


def _iter_verified_redactions(pit_dir: Path):
    """Yield (path, dict) for every coverage_status=verified redaction.
    N7 fix: raise on corrupt files; the gate must fail rather than
    silently skip a tampered record."""
    flat = pit_dir / "redactions.json"
    if flat.exists():
        try:
            with flat.open() as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            raise _GateFailure(f"{flat}: unreadable or malformed JSON ({exc})")
        for r in data.get("redactions") or []:
            if r.get("coverage_status") == "verified":
                yield flat, r
    for act_dir in pit_dir.iterdir():
        if not act_dir.is_dir():
            continue
        red_root = act_dir / "redactions"
        if not red_root.exists():
            continue
        for rpath in red_root.rglob("*.json"):
            try:
                with rpath.open() as f:
                    r = json.load(f)
            except (OSError, json.JSONDecodeError) as exc:
                raise _GateFailure(f"{rpath}: unreadable or malformed JSON ({exc})")
            if isinstance(r, dict) and r.get("coverage_status") == "verified":
                yield rpath, r


def _iter_amendment_events(pit_dir: Path):
    """Yield (path, dict) for every amendment_event across flat + per-act."""
    flat = pit_dir / "amendment_events.json"
    if flat.exists():
        with flat.open() as f:
            data = json.load(f)
        for ev in data.get("amendment_events") or []:
            yield flat, ev
    for act_dir in pit_dir.iterdir():
        if not act_dir.is_dir():
            continue
        per_act = act_dir / "amendment_events.json"
        if per_act.exists():
            with per_act.open() as f:
                data = json.load(f)
            for ev in data.get("amendment_events") or []:
                yield per_act, ev


def _load_signed_adjudications(pit_dir: Path) -> dict[str, dict]:
    """Return {redaction_id: latest_redaction_sign_record} from the ledger.
    N7 fix: raise on malformed ledger — a tampered revocation record
    silently skipped would let a revoked redaction ship."""
    ledger = pit_dir / "adjudications.jsonl"
    out: dict[str, dict] = {}
    if not ledger.exists():
        return out
    for i, line in enumerate(ledger.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise _GateFailure(f"adjudications.jsonl line {i}: malformed ({exc})")
        if rec.get("record_type") == "redaction_sign":
            out[rec["subject_id"]] = rec
        elif rec.get("record_type") == "revocation":
            out.pop(rec.get("subject_id"), None)
    return out


def pit_build_gate(pit_dir: Path) -> int:
    """Design §11.3 build-time hash gate. Returns 0 on pass, EXIT_SIG_FAILURE
    on any signature mismatch, dangling FK, or reverse-FK orphan.

    Checks performed:
      1. verify_signature() recomputation must match sha256_signed.
      2. For each source_amendment_event_id (forward FK):
         a. event exists in amendment_events stock.
         b. event.verified == True.
         c. ledger has a redaction_sign record for this redaction whose
            artifact_sha256 == redaction.sha256_signed.
      3. N7 fix: reverse FK — every un-revoked redaction_sign in the
         ledger must match a live verified redaction with the same hash.
      4. N7 fix: verified redactions must have non-empty
         source_amendment_event_ids (an enact R_0 cites its enacting event).
      5. N7 fix: unreadable/malformed JSON anywhere → fail, not skip.
    """
    pit_dir = pit_dir.resolve()
    failures: list[str] = []

    try:
        events_by_id: dict[str, dict] = {}
        for _p, ev in _iter_amendment_events(pit_dir):
            eid = ev.get("event_id")
            if eid:
                events_by_id[eid] = ev
        signed_ledger = _load_signed_adjudications(pit_dir)
        verified_redactions_by_id: dict[str, dict] = {}
        for rpath, red in _iter_verified_redactions(pit_dir):
            rid = red.get("redaction_id") or ""
            if rid:
                verified_redactions_by_id[rid] = red
    except _GateFailure as exc:
        print(f"[pit_build_gate] FAIL: {exc}", file=sys.stderr)
        return EXIT_SIG_FAILURE

    seen_any = bool(verified_redactions_by_id)
    for rid, red in verified_redactions_by_id.items():
        if not red.get("sha256_signed"):
            failures.append(f"{rid}: verified redaction missing sha256_signed")
            continue
        if not verify_signature(red):
            reason = signature_mismatch_reason(red) or "unknown"
            failures.append(f"{rid}: signature verification failed — {reason}")
            continue
        src_ids = red.get("source_amendment_event_ids") or []
        if not src_ids:
            failures.append(f"{rid}: verified redaction has empty source_amendment_event_ids")
        for eid in src_ids:
            ev = events_by_id.get(eid)
            if ev is None:
                failures.append(f"{rid}: dangling source_amendment_event_id `{eid}` (no matching event)")
                continue
            if not ev.get("verified"):
                failures.append(
                    f"{rid}: source event `{eid}` has verified=false; signed redaction cannot cite it"
                )
        if signed_ledger and rid in signed_ledger:
            if signed_ledger[rid].get("artifact_sha256") != red["sha256_signed"]:
                failures.append(
                    f"{rid}: ledger sha256 drift — ledger has "
                    f"{signed_ledger[rid].get('artifact_sha256', '<none>')[:16]}…, "
                    f"redaction has {red['sha256_signed'][:16]}…"
                )
        elif (pit_dir / "adjudications.jsonl").exists() and rid not in signed_ledger:
            failures.append(
                f"{rid}: no un-revoked redaction_sign record in ledger (either never signed or later revoked)"
            )

    # N7 reverse-FK check: every ledger redaction_sign must have a live
    # matching verified redaction. An un-revoked sign with no on-disk
    # redaction means a signed record got deleted after signing.
    for rid, rec in signed_ledger.items():
        if rid not in verified_redactions_by_id:
            failures.append(
                f"{rid}: ledger carries un-revoked redaction_sign but no verified redaction exists on disk"
            )

    if not seen_any and not signed_ledger:
        print("[pit_build_gate] no verified redactions found — nothing to check")
        return 0

    for f in failures:
        print(f"[pit_build_gate] FAIL: {f}", file=sys.stderr)
    if failures:
        print(f"[pit_build_gate] {len(failures)} failure(s); aborting build with exit code {EXIT_SIG_FAILURE}", file=sys.stderr)
        return EXIT_SIG_FAILURE
    print("[pit_build_gate] GATE CLEAR")
    return 0


def main() -> int:
    """CLI entry — scan a pit_dir and exit with the gate result."""
    import argparse
    ap = argparse.ArgumentParser(description="PIT build-time signature + FK gate (NZML-081 §11.3)")
    ap.add_argument("--pit-dir", default=str(_REPO / "data" / "pit"))
    args = ap.parse_args()
    return pit_build_gate(Path(args.pit_dir))


if __name__ == "__main__":
    sys.exit(main())
