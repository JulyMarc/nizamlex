#!/usr/bin/env python3
"""NZML-067: machine-translate a BOE-ingested act's article bodies AR→EN
via Haiku 4.5. Generalises `scripts/mt_labor.py` to accept any act_id
whose extracted JSON lives at `data/extracted/boe-<slug>.json`.

Usage:
  .venv/bin/python3 scripts/mt_boe_act.py --slug arbitration-law [--budget 5]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = "claude-haiku-4-5-20251001"
DEFAULT_BUDGET_USD = 8.0
PER_CALL_TIMEOUT_S = 180
MAX_ERROR_STREAK = 3

PROMPT_TEMPLATE = (
    "Translate this Saudi {act_title} article from Arabic to English.\n"
    "Preserve: article references, Royal Decree numbers (M/X), Hijri dates,\n"
    "money amounts (SAR), authority names (committee / tribunal / ministry\n"
    "names). Do not summarize. Do not interpret. Do not add content not in\n"
    "the Arabic text. Do not use markdown emphasis. Output ONLY the English\n"
    "translation of the article body, no preamble.\n\n"
    "Arabic text:\n\n{body}"
)


def already_translated(path: pathlib.Path) -> set[int]:
    done: set[int] = set()
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("number") is not None and rec.get("body_en"):
            done.add(rec["number"])
    return done


def translate_one(body_ar: str, act_title: str) -> tuple[str | None, float, str | None, str | None]:
    prompt = PROMPT_TEMPLATE.format(body=body_ar, act_title=act_title)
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
    ap.add_argument("--slug", required=True, help="e.g. 'arbitration-law' → data/extracted/boe-arbitration-law.json")
    ap.add_argument("--budget", type=float, default=DEFAULT_BUDGET_USD)
    args = ap.parse_args()

    src = ROOT / "data" / "extracted" / f"boe-{args.slug}.json"
    out = ROOT / "data" / "extracted" / f"boe-{args.slug}.en.jsonl"
    if not src.exists():
        print(f"missing {src}", file=sys.stderr)
        return 2

    data = json.loads(src.read_text(encoding="utf-8"))
    act_title = data.get("act", {}).get("title_en") or args.slug
    articles = data["articles"]
    done = already_translated(out)
    todo = [a for a in articles if a.get("body_ar") and a["number"] not in done]
    print(f"{args.slug}: {len(articles)} articles · {len(done)} translated · {len(todo)} todo · budget ${args.budget:.2f}", flush=True)

    total_cost = 0.0
    error_streak = 0
    t0 = time.time()
    with out.open("a", encoding="utf-8") as fh:
        for i, art in enumerate(todo, 1):
            n = art["number"]
            body_ar = art["body_ar"]
            body_en, cost, stop_reason, err = translate_one(body_ar, act_title)
            total_cost += cost
            rec = {
                "number": n,
                "body_en": body_en,
                "cost_usd": cost,
                "stop_reason": stop_reason,
                "error": err,
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            if err:
                print(f"[{i}/{len(todo)}] Art {n}: ERROR {err[:120]} · total ${total_cost:.4f}", flush=True)
                error_streak += 1
                if error_streak >= MAX_ERROR_STREAK:
                    print(f"ABORT: {MAX_ERROR_STREAK} errors in a row", flush=True)
                    return 3
            else:
                error_streak = 0
                print(f"[{i}/{len(todo)}] Art {n}: {len(body_en or '')} chars · ${cost:.4f} · total ${total_cost:.4f}", flush=True)
            if args.budget > 0 and total_cost >= args.budget:
                print(f"BUDGET CAP ${args.budget:.2f} reached at {i}/{len(todo)}", flush=True)
                return 0
    elapsed = time.time() - t0
    print(f"\n{args.slug}: done · {len(todo)} articles · ${total_cost:.4f} · {elapsed:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
