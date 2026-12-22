#!/usr/bin/env python3
"""NZML-039 step: re-translate MAJOR/REJECT decisions via Fable.

Reads qa-decisions.jsonl, picks ids with verdict MAJOR or REJECT, re-translates
their body_ar through Fable (same prompt as Haiku batch), appends new records
to gstc-verified-decisions.en.jsonl (merge picks the LATEST entry per id).

Usage:
  scripts/retranslate_fable.py                      # all MAJOR/REJECT
  scripts/retranslate_fable.py --ids a,b,c          # specific ids only
  scripts/retranslate_fable.py --budget 30          # soft USD cap
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "extracted" / "gstc-verified-decisions.json"
QA = ROOT / "data" / "extracted" / "qa-decisions.jsonl"
OUT = ROOT / "data" / "extracted" / "gstc-verified-decisions.en.jsonl"

MODEL = "claude-fable-5"
PER_CALL_TIMEOUT_S = 300

PROMPT_TEMPLATE = (
    "Translate this Saudi tax-committee decision from Arabic to English.\n"
    "Preserve: decision references, article numbers, dates (Hijri + AD),\n"
    "money amounts (SAR), committee name (first/higher appellate committee),\n"
    "party roles (claimant/respondent). Do not summarize. Do not interpret.\n"
    "Do not add content that is not in the Arabic text. Do not use markdown\n"
    "emphasis. Output ONLY the English translation, no preamble.\n\n"
    "Arabic text:\n\n{body}"
)


def collect_target_ids(qa_path: pathlib.Path) -> list[str]:
    """Return ids with verdict in {MAJOR, REJECT}, de-duplicated preserving order."""
    ids: list[str] = []
    seen: set[str] = set()
    if not qa_path.exists():
        return ids
    for line in qa_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        vid = r.get("id")
        if not vid:
            continue
        v = str(r.get("verdict") or "").upper()
        if v in ("MAJOR", "REJECT") and vid not in seen:
            seen.add(vid)
            ids.append(vid)
    return ids


def translate_one(body_ar: str) -> tuple[str | None, float, str | None, str | None]:
    prompt = PROMPT_TEMPLATE.format(body=body_ar)
    proc = subprocess.run(
        ["claude", "--print", "--model", MODEL, "--output-format", "json", "--input-format", "text"],
        input=prompt,
        capture_output=True,
        text=True,
        timeout=PER_CALL_TIMEOUT_S,
    )
    if proc.returncode != 0:
        return None, 0.0, None, (proc.stderr or proc.stdout)[:400]
    try:
        obj = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return None, 0.0, None, f"json decode: {exc}; head={proc.stdout[:200]!r}"
    if obj.get("is_error"):
        return None, float(obj.get("total_cost_usd") or 0), obj.get("stop_reason"), (obj.get("result") or "")[:400]
    return (obj.get("result") or "").strip(), float(obj.get("total_cost_usd") or 0), obj.get("stop_reason"), None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", type=str, default="", help="comma-separated ids (overrides qa_decisions parse)")
    ap.add_argument("--budget", type=float, default=30.0, help="soft USD cap for this run")
    ap.add_argument("--label", type=str, default="fable-retranslate", help="source label stored in each record")
    args = ap.parse_args()

    data = json.loads(SRC.read_text(encoding="utf-8"))
    by_id = {d["id"]: d for d in data["decisions"]}

    if args.ids.strip():
        target_ids = [s.strip() for s in args.ids.split(",") if s.strip()]
    else:
        target_ids = collect_target_ids(QA)
    target_ids = [i for i in target_ids if i in by_id]
    print(f"target ids: {len(target_ids)}; budget: ${args.budget:.2f}", flush=True)

    total_cost = 0.0
    errors = 0
    with OUT.open("a", encoding="utf-8") as fh:
        for i, dec_id in enumerate(target_ids, 1):
            body_ar = by_id[dec_id].get("body_ar") or ""
            if not body_ar.strip():
                continue
            t0 = time.time()
            body_en, cost, stop_reason, err = translate_one(body_ar)
            dt = time.time() - t0
            total_cost += cost
            if err:
                errors += 1
                print(f"[{i}/{len(target_ids)}] {dec_id} ERROR cost=${cost:.4f} err={err}", file=sys.stderr, flush=True)
                continue
            rec = {
                "id": dec_id,
                "body_en": body_en,
                "cost_usd": round(cost, 6),
                "stop_reason": stop_reason,
                "duration_s": round(dt, 1),
                "body_ar_len": len(body_ar),
                "body_en_len": len(body_en or ""),
                "source": args.label,
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            print(f"[{i}/{len(target_ids)}] {dec_id} ar={len(body_ar)}c en={len(body_en or '')}c cost=${cost:.4f} total=${total_cost:.2f} dt={dt:.1f}s", flush=True)
            if total_cost >= args.budget:
                print(f"BUDGET CAP ${args.budget:.2f} hit at {i}/{len(target_ids)}", flush=True)
                break

    print("")
    print(f"DONE. target={len(target_ids)} retranslated_ok={i - errors if target_ids else 0} errors={errors} total_cost=${total_cost:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
