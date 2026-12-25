#!/usr/bin/env python3
"""Owner approval as one batch: unamended articles of the VAT Law (NZML-088) or, with --act, an act
whose text never changed (NZML-103, NZML-104) or every edition of the E-Invoicing Resolution (NZML-102).

Only the owner runs this with --confirm. Without it, nothing is written: the
script lists what would be signed and prints the confirmation code. The code
covers the comparison report and every version in the batch, so it stops being
valid if any of them changes. Amended articles of the VAT Law are never included.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "src" / "pit")]
import build_einvoicing_res as editions  # noqa: E402
import build_excise_law as excise  # noqa: E402
import build_vat_ir as vat_ir  # noqa: E402
import build_single_version_act as single  # noqa: E402
import build_vat_law as builder  # noqa: E402
import review_server as rs  # noqa: E402

ACT = "sa-vat-law"


def plan(cfg: rs.ServerConfig, state: rs.SessionState) -> tuple[list[tuple[str, str]], dict]:
    """[(event_id, staged file sha256)] for the batch, and what the owner is confirming."""
    fresh = builder.build()  # recompute from the official sources, do not trust the files
    report = (rs._act_dir(cfg) / "comparison-boe-zatca.md").read_text(encoding="utf-8")
    if report != builder.report(fresh["rows"]):
        raise SystemExit("the comparison report is out of date: rebuild with src/pit/build_vat_law.py")
    equal = {f"{ACT}:prov-{n:03d}" for n, boe_zatca, site in fresh["rows"]
             if boe_zatca in ("same", "order") and site == "same" and n not in builder.law.AMENDED}
    built = {r["redaction_id"]: r for r in fresh["redactions"]}
    batch = []
    for ev in state.events:
        if ev["provision_id"] not in equal or ev["verified"]:
            continue
        rid, staged, sha = state.staging_by_event[ev["event_id"]]
        if staged != built[rid]:
            raise SystemExit(f"{rid}: staged version differs from the official source")
        batch.append((ev["event_id"], sha))
    digest = hashlib.sha256(json.dumps([report, batch]).encode("utf-8")).hexdigest()
    return batch, {"articles": len(batch), "report_sha256": hashlib.sha256(report.encode("utf-8")).hexdigest(),
                   "confirm_code": digest[:12]}


def plan_single(cfg: rs.ServerConfig, state: rs.SessionState) -> tuple[list[tuple[str, str]], dict]:
    """The same for an act built from data/texts: staged files must equal a fresh build."""
    amended = cfg.act_id == editions.ACT
    if cfg.act_id in (excise.ACT, vat_ir.ACT):
        data = {excise.ACT: excise, vat_ir.ACT: vat_ir}[cfg.act_id].build()
    else:
        data = (editions if amended else single).build(cfg.act_id)
    built = {r["redaction_id"]: r for r in data["redactions"]}
    batch = []
    for ev in state.events:
        if ev["verified"]:
            continue
        rid, staged, sha = state.staging_by_event[ev["event_id"]]
        if staged != built[rid]:
            raise SystemExit(f"{rid}: staged version differs from data/texts")
        batch.append((ev["event_id"], sha))
    names = [name for _, name in editions.EDITIONS] if amended else [cfg.act_id]
    if cfg.act_id in (excise.ACT, vat_ir.ACT):
        names.append(f"{cfg.act_id}.earlier")
    text_sha = hashlib.sha256(b"".join((ROOT / "data" / "texts" / f"{n}.ar.txt").read_bytes() for n in names)).hexdigest()
    digest = hashlib.sha256(json.dumps([text_sha, batch]).encode("utf-8")).hexdigest()
    return batch, {"articles": len(batch), "text_sha256": text_sha, "confirm_code": digest[:12]}


def approve(cfg: rs.ServerConfig, state: rs.SessionState, httpd_lock, batch, evidence) -> None:
    manager = rs.DeferredCommitManager(cfg, state, httpd_lock)
    for event_id, sha in batch:
        event = rs._find_event(state, event_id)
        with httpd_lock:
            manager._commit_locked(rs.PendingCommit(
                event_id=event_id, event_snapshot=dict(event),
                event_hash_at_enqueue=rs._event_canonical_hash(event), proposed_sha256_at_enqueue=sha,
                reason=None, created_at=time.time(), source_uqn_pdf_sha256=None, evidence=evidence))
        if state.failed_commits:
            raise SystemExit(f"stopped at {event_id}: {state.failed_commits[-1]['error']}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pit-dir", default=str(ROOT / "data" / "pit"))
    ap.add_argument("--confirm", metavar="CODE", help="owner only: sign the batch")
    ap.add_argument("--act", default=ACT, choices=[ACT, *single.ACTS, editions.ACT, excise.ACT, vat_ir.ACT])
    ap.add_argument("--delegated-basis", metavar="TEXT",
                    help="an agent signs on the owner's explicit instruction: what the owner decided and on what basis")
    args = ap.parse_args()
    cfg = rs.ServerConfig(pit_dir=Path(args.pit_dir).resolve(), act_id=args.act, port=0, token="", git_commit=rs._git_head(ROOT))
    state = rs.SessionState(config=cfg)
    rs.acquire_lock(cfg)
    try:
        rs.startup_reconciliation(cfg, state)
        if state.validator_errors:
            raise SystemExit("validator errors in data/pit: " + "; ".join(state.validator_errors[:3]))
        batch, info = plan(cfg, state) if args.act == ACT else plan_single(cfg, state)
        if not batch:
            print("nothing left to approve in the batch")
            return 0
        if args.confirm is None:
            what = ("unamended since 2018-01-01, same text in BOE, ZATCA and on our site" if args.act == ACT
                    else "all editions, text read from the official page images" if args.act == editions.ACT
                    else "all versions; the first texts of Articles 25 and 27 match the signed original of 2017"
                    if args.act == excise.ACT
                    else "all versions of 82 articles; earlier texts rebuilt from ZATCA's table and compared with four editions"
                    if args.act == vat_ir.ACT
                    else "never amended, text read from the official page images")
            print(f"{len(batch)} {'versions' if args.act in (editions.ACT, excise.ACT, vat_ir.ACT) else 'articles'}, {what}.\n"
                  f"Text: {rs._act_dir(cfg) / 'comparison-boe-zatca.md' if args.act == ACT else ROOT / 'data' / 'texts' / (args.act + '.ar.txt')}\n"
                  f"To sign them, the owner runs this again with: --confirm {info['confirm_code']}")
            return 0
        if args.confirm != info["confirm_code"]:
            raise SystemExit("wrong or outdated confirmation code; nothing was signed")
        evidence = {"batch": info}
        if args.delegated_basis:
            evidence["delegation"] = {"approved_by": "owner", "owner_viewed_text": False, "basis": args.delegated_basis}
        approve(cfg, state, rs.threading.Lock(), batch, evidence)
        print(f"signed {len(batch)} articles")
        return 0
    finally:
        rs.release_lock(cfg)


if __name__ == "__main__":
    sys.exit(main())
