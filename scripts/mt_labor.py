#!/usr/bin/env python3
"""NZML-043c: machine-translate Labor Law article bodies AR→EN via Haiku 4.5.

Mirrors scripts/mt_decisions.py pattern. Reads data/extracted/boe-labor-law.json
(243 articles), emits per-article {id, body_en, cost, stop_reason} rows to
data/extracted/boe-labor-law.en.jsonl (idempotent on re-run).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "extracted" / "boe-labor-law.json"
OUT = ROOT / "data" / "extracted" / "boe-labor-law.en.jsonl"

MODEL = "claude-haiku-4-5-20251001"
DEFAULT_BUDGET_USD = 15.0
PER_CALL_TIMEOUT_S = 120
MAX_ERROR_STREAK = 3

PROMPT_TEMPLATE = (
    "Translate this Saudi Labor Law article from Arabic to English.\n"
    "Preserve: article references, Royal Decree numbers (M/X), Hijri dates,\n"
    "money amounts (SAR), authority names (Ministry of Human Resources,\n"
    "etc.). Do not summarize. Do not interpret. Do not add content not in\n"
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


def translate_one(body_ar: str) -> tuple[str | None, float, str | None, str | None]:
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
    return (obj.get("result") or "").strip(), float(obj.get("total_cost_usd") or 0), obj.get("stop_reason"), None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--budget", type=float, default=DEFAULT_BUDGET_USD)
    args = ap.parse_args()

    data = json.loads(SRC.read_text(encoding="utf-8"))
    articles = data["articles"]
    done = already_translated(OUT)
    todo = [a for a in articles if a["number"] not in done and (a.get("body_ar") or "").strip()]
    if args.limit:
        todo = todo[: args.limit]
    print(f"source: {len(articles)} articles; translated: {len(done)}; todo: {len(todo)}; budget cap: ${args.budget:.2f}", flush=True)

    total_cost = 0.0
    error_streak = 0
    truncated: list[int] = []
    errors: list[tuple[int, str]] = []
    with OUT.open("a", encoding="utf-8") as fh:
        for i, a in enumerate(todo, 1):
            body_ar = a["body_ar"]
            t0 = time.time()
            body_en, cost, stop_reason, err = translate_one(body_ar)
            dt = time.time() - t0
            total_cost += cost
            if err:
                errors.append((a["number"], err))
                error_streak += 1
                print(f"[{i}/{len(todo)}] art{a['number']} ERROR cost=${cost:.4f} streak={error_streak} err={err}", file=sys.stderr, flush=True)
                if error_streak >= MAX_ERROR_STREAK:
                    print(f"STOP: {MAX_ERROR_STREAK} errors in a row (rate/quota)", flush=True)
                    break
                continue
            error_streak = 0
            rec = {
                "number": a["number"],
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
                truncated.append(a["number"])
            if i <= 3 or i % 20 == 0 or i == len(todo):
                avg = total_cost / max(i, 1)
                est_total = avg * len(todo)
                print(
                    f"[{i}/{len(todo)}] art{a['number']} ar={len(body_ar)}c en={len(body_en or '')}c cost=${cost:.4f} "
                    f"total=${total_cost:.2f} proj=${est_total:.2f} stop={stop_reason} dt={dt:.1f}s",
                    flush=True,
                )
            if args.budget > 0 and total_cost >= args.budget:
                print(f"BUDGET CAP ${args.budget:.2f} reached at {i}/{len(todo)}", flush=True)
                break

    print("")
    print(f"DONE: wrote to {OUT}")
    print(f"total_cost_usd: {total_cost:.4f}")
    print(f"errors: {len(errors)}")
    print(f"truncated (non-end_turn): {len(truncated)}")
    if truncated[:5]:
        print(f"  first: {truncated[:5]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
