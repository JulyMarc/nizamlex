#!/usr/bin/env python3
"""Machine-translate GSTC decision AR bodies → EN via Claude Haiku 4.5.

NZML-039. Idempotent: skips ids already in gstc-verified-decisions.en.jsonl.
Soft cap on total spend; stops cleanly when reached.

Uses `claude --print` subprocess (no stand-alone API key needed on karab).
Per-call overhead includes Claude Code system-prompt cache tokens, which is
accounted in each response's total_cost_usd.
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
OUT = ROOT / "data" / "extracted" / "gstc-verified-decisions.en.jsonl"

MODEL = "claude-haiku-4-5-20251001"
DEFAULT_BUDGET_USD = 40.0  # soft cap in USD; set >$32 projection to allow headroom
PER_CALL_TIMEOUT_S = 300
MAX_ERROR_STREAK = 3  # stop if N errors in a row (likely rate/quota exhaustion)

PROMPT_TEMPLATE = (
    "Translate this Saudi tax-committee decision from Arabic to English.\n"
    "Preserve: decision references, article numbers, dates (Hijri + AD),\n"
    "money amounts (SAR), committee name (first/higher appellate committee),\n"
    "party roles (claimant/respondent). Do not summarize. Do not interpret.\n"
    "Output ONLY the English translation, no preamble, no commentary.\n\n"
    "Arabic text:\n\n{body}"
)


def already_translated(path: pathlib.Path) -> set[str]:
    done: set[str] = set()
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("id") and rec.get("body_en"):
            done.add(rec["id"])
    return done


def translate_one(body_ar: str) -> tuple[str | None, float, str | None, str | None]:
    """Return (body_en, cost_usd, stop_reason, err)."""
    prompt = PROMPT_TEMPLATE.format(body=body_ar)
    proc = subprocess.run(
        [
            "claude",
            "--print",
            "--model",
            MODEL,
            "--output-format",
            "json",
            "--input-format",
            "text",
        ],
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
    return (
        (obj.get("result") or "").strip(),
        float(obj.get("total_cost_usd") or 0),
        obj.get("stop_reason"),
        None,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="translate at most N (0 = all)")
    ap.add_argument("--budget", type=float, default=DEFAULT_BUDGET_USD, help="soft cap in USD")
    args = ap.parse_args()

    data = json.loads(SRC.read_text(encoding="utf-8"))
    decisions = data["decisions"]
    done = already_translated(OUT)
    todo = [d for d in decisions if d["id"] not in done]
    if args.limit:
        todo = todo[: args.limit]
    print(f"source: {len(decisions)} decisions; already translated: {len(done)}; todo: {len(todo)}; budget cap: ${args.budget:.2f}", flush=True)

    total_cost = 0.0
    truncated_ids: list[str] = []
    errors: list[tuple[str, str]] = []
    error_streak = 0
    with OUT.open("a", encoding="utf-8") as fh:
        for i, d in enumerate(todo, 1):
            body_ar = d.get("body_ar") or ""
            if not body_ar.strip():
                continue
            t0 = time.time()
            body_en, cost, stop_reason, err = translate_one(body_ar)
            dt = time.time() - t0
            total_cost += cost
            if err:
                errors.append((d["id"], err))
                error_streak += 1
                print(f"[{i}/{len(todo)}] {d['id']} ERROR cost=${cost:.4f} streak={error_streak} err={err}", file=sys.stderr, flush=True)
                if error_streak >= MAX_ERROR_STREAK:
                    print(f"STOP: {MAX_ERROR_STREAK} errors in a row (likely rate/quota exhaustion). Partial progress saved.", flush=True)
                    break
            else:
                error_streak = 0
                rec = {
                    "id": d["id"],
                    "body_en": body_en,
                    "cost_usd": round(cost, 6),
                    "stop_reason": stop_reason,
                    "duration_s": round(dt, 1),
                    "body_ar_len": len(body_ar),
                    "body_en_len": len(body_en or ""),
                }
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
                if stop_reason not in (None, "end_turn", "stop_sequence"):
                    truncated_ids.append(d["id"])
            if i <= 3 or i % 10 == 0 or i == len(todo):
                avg = total_cost / max(i, 1)
                est_total = avg * len(todo)
                ar_c = len(body_ar)
                en_c = len(body_en or "")
                print(
                    f"[{i}/{len(todo)}] {d['id']} ar={ar_c}c en={en_c}c cost=${cost:.4f} "
                    f"total=${total_cost:.2f} proj=${est_total:.2f} stop={stop_reason} dt={dt:.1f}s",
                    flush=True,
                )
            if args.budget > 0 and total_cost >= args.budget:
                print(f"BUDGET CAP ${args.budget:.2f} reached after {i}/{len(todo)}; stopping cleanly.", flush=True)
                break

    print("")
    print(f"DONE: wrote to {OUT}")
    print(f"total_cost_usd: {total_cost:.4f}")
    print(f"errors: {len(errors)}")
    print(f"truncated (non-end_turn stop_reason): {len(truncated_ids)} ids")
    if truncated_ids[:5]:
        print(f"  first few: {truncated_ids[:5]}")
    if errors[:3]:
        for eid, msg in errors[:3]:
            print(f"  err {eid}: {msg[:200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
