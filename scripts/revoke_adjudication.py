#!/usr/bin/env python3
"""NZML-081 revocation CLI (design doc §13.1).

Use case: an owner-approved sign-off is later discovered to be wrong
(OCR error in the source, extractor bug, mis-identified instrument).
The deferred-commit 3-second undo window is closed, so the only path
back is a revocation entry.

What this script does, inside a single transaction (same §3.3 journal
+ ledger + atomic rename stack as review_server.py):

  1. Load the signed redaction from disk.
  2. Append `record_type: revocation` to adjudications.jsonl, referencing
     `target_sha256_signed` + `target_adjudication_id`.
  3. Clear signature fields (sha256_signed/signed_at/signed_by → null).
  4. Demote `coverage_status` to `gap_unreconstructed`.
  5. Optionally demote source events back to `verified: false`
     (--unverify-events).
  6. Re-run pit_validator; refuse to persist if invariants break.

Explicitly NOT auto-git-committed. The owner adds a commit afterwards.
"""
from __future__ import annotations

import argparse
import json
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.review_server import (  # noqa: E402
    AdjudicationRecord,
    ServerConfig,
    SessionState,
    _execute_transaction,
    _git_head,
    _ledger_path,
    _redaction_path,
    _run_validator,
    acquire_lock,
    release_lock,
    startup_reconciliation,
)


def _find_target_adjudication(ledger: Path, redaction_id: str, target_sha: str) -> str | None:
    """Return the adjudication_id of the latest redaction_sign for this id,
    None if none matches. target_sha must equal that record's artifact_sha256."""
    if not ledger.exists():
        return None
    match = None
    for line in ledger.read_text().splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("record_type") != "redaction_sign":
            continue
        if rec.get("subject_id") != redaction_id:
            continue
        if rec.get("artifact_sha256") != target_sha:
            continue
        match = rec.get("adjudication_id")
    return match


def main() -> int:
    ap = argparse.ArgumentParser(description="Revoke a signed PIT redaction")
    ap.add_argument("--act", required=True)
    ap.add_argument("--redaction-id", required=True)
    ap.add_argument("--reason", required=True, help="Non-empty rationale; written to adjudications.jsonl")
    ap.add_argument("--pit-dir", default=str(ROOT / "data" / "pit"))
    ap.add_argument(
        "--unverify-events",
        action="store_true",
        help="Also demote source_amendment_event_ids back to verified=false (owner decision)",
    )
    ap.add_argument(
        "--source-uqn-pdf-sha256",
        default=None,
        help="Evidence hash of the UQN scan under review (null if not re-fetched yet)",
    )
    args = ap.parse_args()

    if not args.reason.strip() or len(args.reason.strip()) < 10:
        print("[revoke] --reason must be >= 10 non-whitespace chars", file=sys.stderr)
        return 2

    pit = Path(args.pit_dir).resolve()
    cfg = ServerConfig(
        pit_dir=pit,
        act_id=args.act,
        port=0,
        token=secrets.token_hex(16),
        git_commit=_git_head(ROOT),
    )
    state = SessionState(config=cfg)
    acquire_lock(cfg)
    try:
        startup_reconciliation(cfg, state)
        rid = args.redaction_id
        rpath = _redaction_path(cfg, rid)
        if not rpath.exists():
            print(f"[revoke] {rpath} does not exist", file=sys.stderr)
            return 3
        with rpath.open() as f:
            red = json.load(f)
        prior_sig = red.get("sha256_signed")
        if not prior_sig:
            print(f"[revoke] redaction {rid} is not signed — nothing to revoke", file=sys.stderr)
            return 4
        target_adj = _find_target_adjudication(_ledger_path(cfg), rid, prior_sig)
        if target_adj is None:
            print(
                f"[revoke] WARN: no redaction_sign record found in ledger for {rid}@{prior_sig[:16]}…; "
                "revocation will still proceed but the audit trail will be partial",
                file=sys.stderr,
            )

        # Build the demoted record. Preserve everything except signature +
        # coverage_status. Keep source_amendment_event_ids unless --unverify-events
        # flipped (the caller may want them unlinked separately).
        demoted = dict(red)
        demoted["sha256_signed"] = None
        demoted["signed_at"] = None
        demoted["signed_by"] = None
        demoted["coverage_status"] = "gap_unreconstructed"

        event_mutations = None
        if args.unverify_events:
            src_ids = set(red.get("source_amendment_event_ids") or [])
            new_events: list[dict] = []
            touched = 0
            for ev in state.events:
                if ev.get("event_id") in src_ids and ev.get("verified"):
                    new_ev = dict(ev)
                    new_ev["verified"] = False
                    new_ev["verified_by"] = None
                    new_ev["verified_at"] = None
                    new_events.append(new_ev)
                    touched += 1
                else:
                    new_events.append(ev)
            event_mutations = new_events
            print(f"[revoke] --unverify-events: demoted {touched} source event(s)", file=sys.stderr)

        rec = AdjudicationRecord(
            record_type="revocation",
            subject_id=rid,
            decision="revoke",
            reason=None,
            artifact_sha256=prior_sig,
            payload={
                "target_sha256_signed": prior_sig,
                "target_adjudication_id": target_adj,
                "rationale": args.reason.strip(),
            },
            source_uqn_pdf_sha256=args.source_uqn_pdf_sha256,
        )
        # Execute the transaction (journal → ledger → files).
        payload = _execute_transaction(
            cfg, state, rec,
            event_mutations=event_mutations,
            redaction_writes=[{"redaction_id": rid, "record": demoted}],
        )
        # Post-write validator check.
        errors, _warnings = _run_validator(cfg)
        if errors:
            print("[revoke] post-write validator reports errors:", file=sys.stderr)
            for e in errors[:10]:
                print(f"  - {e}", file=sys.stderr)
            return 5
        print(f"[revoke] OK — {rid} demoted; adjudication_id={payload['adjudication_id']}")
        print("        git add data/pit/ && git commit -m 'NZML-081 revoke {}'".format(rid))
        return 0
    finally:
        release_lock(cfg)


if __name__ == "__main__":
    sys.exit(main())
