#!/usr/bin/env python3
"""NZML-missing-EN: Haiku MT for Phase 2A acts whose sa-tax-ref EN is incomplete.

Targets: sa-vat-ir (78/82 missing), sa-cit-law (69/69), sa-cit-ir (73/75).
Translates only articles where body_en is empty. Emits JSONL of translations,
then run merge_phase2a_en.py to inject body_en back into each act's phase2a.json.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "extracted" / "phase2a-missing-en.jsonl"
TARGETS = ["sa-vat-ir", "sa-cit-law", "sa-cit-ir"]

MODEL = "claude-haiku-4-5-20251001"
PER_CALL_TIMEOUT_S = 120

PROMPT_TEMPLATE = (
    "Translate this Saudi tax-law article from Arabic to English.\n"
    "Preserve: article references, Royal Decree numbers (M/X), Hijri dates,\n"
    "money amounts (SAR), authority names (ZATCA, GAZT, Ministry of Finance),\n"
    "tax terminology (VAT = ضريبة القيمة المضافة, excise = الضريبة الانتقائية,\n"
    "etc.). Do not summarize. Do not interpret. Do not add content not in the\n"
    "Arabic text. Do not use markdown emphasis. Output ONLY the English\n"
    "translation of the article body, no preamble.\n\n"
    "Arabic text:\n\n{body}"
)


def already_done(path: pathlib.Path) -> set[tuple[str, str]]:
    done: set[tuple[str, str]] = set()
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("act_id") and r.get("article_key") and r.get("body_en"):
            done.add((r["act_id"], r["article_key"]))
    return done


def translate_one(body_ar: str):
    prompt = PROMPT_TEMPLATE.format(body=body_ar)
    proc = subprocess.run(
        ["claude", "--print", "--model", MODEL, "--output-format", "json", "--input-format", "text"],
        input=prompt, capture_output=True, text=True, timeout=PER_CALL_TIMEOUT_S,
    )
    if proc.returncode != 0:
        return None, 0.0, None, (proc.stderr or proc.stdout)[:400]
    try:
        obj = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return None, 0.0, None, f"json: {exc}"
    if obj.get("is_error"):
        return None, float(obj.get("total_cost_usd") or 0), obj.get("stop_reason"), (obj.get("result") or "")[:400]
    return (obj.get("result") or "").strip(), float(obj.get("total_cost_usd") or 0), obj.get("stop_reason"), None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=15.0)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    done = already_done(OUT)
    tasks: list[tuple[str, str, str]] = []
    for aid in TARGETS:
        data = json.loads((ROOT / "data" / "extracted" / f"{aid}.phase2a.json").read_text())
        for art in data["articles"]:
            if (art.get("body_en") or "").strip():
                continue
            if (aid, art["article_key"]) in done:
                continue
            body_ar = (art.get("body_ar") or "").strip()
            if body_ar:
                tasks.append((aid, art["article_key"], body_ar))
    if args.limit:
        tasks = tasks[: args.limit]
    print(f"Targets {TARGETS}; todo: {len(tasks)}; budget: ${args.budget:.2f}", flush=True)

    total_cost = 0.0
    errs = 0
    with OUT.open("a", encoding="utf-8") as fh:
        for i, (aid, k, body_ar) in enumerate(tasks, 1):
            t0 = time.time()
            body_en, cost, stop, err = translate_one(body_ar)
            dt = time.time() - t0
            total_cost += cost
            if err:
                errs += 1
                print(f"[{i}/{len(tasks)}] {aid}#{k} ERROR cost=${cost:.4f} err={err}", file=sys.stderr, flush=True)
                continue
            rec = {
                "act_id": aid, "article_key": k, "body_en": body_en,
                "cost_usd": round(cost, 6), "stop_reason": stop, "duration_s": round(dt, 1),
                "body_ar_len": len(body_ar), "body_en_len": len(body_en or ""),
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            if i <= 3 or i % 20 == 0 or i == len(tasks):
                avg = total_cost / max(i, 1)
                proj = avg * len(tasks)
                print(f"[{i}/{len(tasks)}] {aid}#{k} ar={len(body_ar)}c en={len(body_en or '')}c cost=${cost:.4f} total=${total_cost:.2f} proj=${proj:.2f} stop={stop} dt={dt:.1f}s", flush=True)
            if total_cost >= args.budget:
                print(f"BUDGET CAP ${args.budget:.2f} at {i}/{len(tasks)}", flush=True)
                break

    print(f"\nDONE: {OUT}\ntotal=${total_cost:.4f}  errors={errs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
