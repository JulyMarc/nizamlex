#!/usr/bin/env python3
"""Stratified QA of Haiku MT translations via Fable.

NZML-039 quality gate: sample 10-20% of translated decisions, Fable reviews
each AR↔EN pair for number/date/ID/party/principle fidelity. Writes per-id
verdict JSONL. Decisions flagged MAJOR/REJECT can be re-translated via Fable
in a follow-up pass.

Stratification:
  - 50 random baseline (uniform)
  - 50 targeted on "risky" categories:
      * longest 20% by body_ar (truncation risk)
      * shortest 10% (over-abstraction risk)
      * pdpl_redactions_count >= 1 (sensitive content)
      * committee_level == "higher" (appellate priority)

Totals ~100 decisions (18% sample). De-duplicated.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "extracted" / "gstc-verified-decisions.json"
MT = ROOT / "data" / "extracted" / "gstc-verified-decisions.en.jsonl"
OUT = ROOT / "data" / "extracted" / "qa-decisions.jsonl"

MODEL = "claude-fable-5"
PER_CALL_TIMEOUT_S = 240

QA_PROMPT = """You are a Saudi-tax-law bilingual QA reviewer. Below is an Arabic GSTC committee decision and its machine-translated English version.

Your job: find concrete fidelity defects. Do NOT style-edit. Do NOT re-translate.

Check each category and reply with a strict JSON object (no markdown, no preamble):
{
  "numbers": "OK" | "ISSUE: <short>",
  "dates": "OK" | "ISSUE: <short>",
  "decision_ids": "OK" | "ISSUE: <short>",
  "parties_committee": "OK" | "ISSUE: <short>",
  "principle_direction": "OK" | "ISSUE: <short>",
  "hallucinations": "OK" | "ISSUE: <short>",
  "verdict": "OK" | "MINOR" | "MAJOR" | "REJECT"
}

Rules:
- "OK" means the EN preserves the AR faithfully for that category.
- "MINOR" = cosmetic issues only (word choice, minor omissions of boilerplate).
- "MAJOR" = one or more factual defects (wrong number/date/ID/role) but overall decision is still comprehensible.
- "REJECT" = principle inverted, hallucinated facts, or so many defects the translation is unsafe to publish.

Arabic original:
---
{body_ar}
---

English MT:
---
{body_en}
---

Output JSON only.
"""


def load_mt() -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not MT.exists():
        return out
    for line in MT.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("id") and rec.get("body_en"):
            out[rec["id"]] = rec
    return out


def already_qaed(path: pathlib.Path) -> set[str]:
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
        if rec.get("id"):
            done.add(rec["id"])
    return done


def pick_sample(decisions: list[dict], translated_ids: set[str], seed: int) -> list[str]:
    translated = [d for d in decisions if d["id"] in translated_ids]
    if not translated:
        return []
    random.seed(seed)
    by_len = sorted(translated, key=lambda d: len(d.get("body_ar") or ""))
    n = len(by_len)
    longest_cut = by_len[int(n * 0.80) :]  # top 20% longest
    shortest_cut = by_len[: int(n * 0.10)]  # bottom 10% shortest
    pdpl = [d for d in translated if (d.get("pdpl_redactions_count") or 0) >= 1]
    higher = [d for d in translated if (d.get("committee_level") or "").lower() == "higher"]

    chosen: set[str] = set()

    # Random baseline: 50 uniform from all translated
    for d in random.sample(translated, min(50, n)):
        chosen.add(d["id"])

    # Targeted: cap each targeted bucket at 15 to keep sample bounded
    def add_sample(bucket: list[dict], k: int) -> None:
        if not bucket:
            return
        for d in random.sample(bucket, min(k, len(bucket))):
            chosen.add(d["id"])

    add_sample(longest_cut, 15)
    add_sample(shortest_cut, 10)
    add_sample(pdpl, 15)
    add_sample(higher, 15)

    return list(chosen)


def qa_one(body_ar: str, body_en: str) -> tuple[dict | None, float, str | None]:
    prompt = QA_PROMPT.replace("{body_ar}", body_ar).replace("{body_en}", body_en)
    proc = subprocess.run(
        ["claude", "--print", "--model", MODEL, "--output-format", "json", "--input-format", "text"],
        input=prompt,
        capture_output=True,
        text=True,
        timeout=PER_CALL_TIMEOUT_S,
    )
    if proc.returncode != 0:
        return None, 0.0, (proc.stderr or proc.stdout)[:400]
    try:
        wrapper = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return None, 0.0, f"wrapper decode: {exc}; head={proc.stdout[:200]!r}"
    if wrapper.get("is_error"):
        return None, float(wrapper.get("total_cost_usd") or 0), (wrapper.get("result") or "")[:400]
    raw = (wrapper.get("result") or "").strip()
    # Strip possible ```json ... ``` wrapping
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:].lstrip()
        if raw.endswith("```"):
            raw = raw[:-3].rstrip()
    try:
        verdict_obj = json.loads(raw)
    except json.JSONDecodeError:
        # Find a JSON object inside raw
        start = raw.find("{")
        end = raw.rfind("}")
        if start >= 0 and end > start:
            try:
                verdict_obj = json.loads(raw[start : end + 1])
            except json.JSONDecodeError:
                return None, float(wrapper.get("total_cost_usd") or 0), f"json parse of verdict failed; raw={raw[:200]!r}"
        else:
            return None, float(wrapper.get("total_cost_usd") or 0), f"no json in verdict; raw={raw[:200]!r}"
    return verdict_obj, float(wrapper.get("total_cost_usd") or 0), None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261221)
    ap.add_argument("--limit", type=int, default=0, help="QA at most N sampled ids (0 = all)")
    ap.add_argument("--budget", type=float, default=50.0, help="soft cap USD")
    args = ap.parse_args()

    data = json.loads(SRC.read_text(encoding="utf-8"))
    decisions = data["decisions"]
    by_id = {d["id"]: d for d in decisions}
    mt = load_mt()
    if not mt:
        print("no MT jsonl yet — run scripts/mt_decisions.py first", file=sys.stderr)
        return 2

    sample_ids = pick_sample(decisions, set(mt.keys()), args.seed)
    already = already_qaed(OUT)
    todo = [i for i in sample_ids if i not in already]
    if args.limit:
        todo = todo[: args.limit]
    print(f"translated: {len(mt)}; sampled: {len(sample_ids)}; already QAed: {len(already)}; todo: {len(todo)}", flush=True)

    counts = {"OK": 0, "MINOR": 0, "MAJOR": 0, "REJECT": 0, "PARSE_FAIL": 0}
    total_cost = 0.0
    error_streak = 0
    with OUT.open("a", encoding="utf-8") as fh:
        for i, dec_id in enumerate(todo, 1):
            d = by_id[dec_id]
            body_ar = d.get("body_ar") or ""
            body_en = (mt[dec_id].get("body_en") or "").strip()
            if not body_ar or not body_en:
                continue
            t0 = time.time()
            verdict_obj, cost, err = qa_one(body_ar, body_en)
            dt = time.time() - t0
            total_cost += cost
            if err or verdict_obj is None:
                counts["PARSE_FAIL"] += 1
                error_streak += 1
                print(f"[{i}/{len(todo)}] {dec_id} QA-ERROR streak={error_streak} err={err}", file=sys.stderr, flush=True)
                if error_streak >= 3:
                    print("STOP: 3 QA errors in a row (likely quota/rate)", flush=True)
                    break
                continue
            error_streak = 0
            verdict = str(verdict_obj.get("verdict") or "").upper()
            if verdict not in counts:
                verdict = "PARSE_FAIL"
            counts[verdict] = counts.get(verdict, 0) + 1
            rec = {
                "id": dec_id,
                "verdict": verdict,
                "detail": verdict_obj,
                "cost_usd": round(cost, 6),
                "duration_s": round(dt, 1),
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            if i <= 3 or i % 10 == 0 or i == len(todo):
                avg = total_cost / max(i, 1)
                est_total = avg * len(todo)
                print(
                    f"[{i}/{len(todo)}] {dec_id} verdict={verdict} cost=${cost:.4f} total=${total_cost:.2f} proj=${est_total:.2f} dt={dt:.1f}s",
                    flush=True,
                )
            if total_cost >= args.budget:
                print(f"BUDGET CAP ${args.budget:.2f} reached at {i}/{len(todo)}", flush=True)
                break

    print("")
    print("verdict distribution:")
    for k in ("OK", "MINOR", "MAJOR", "REJECT", "PARSE_FAIL"):
        print(f"  {k}: {counts.get(k, 0)}")
    print(f"total cost: ${total_cost:.4f}")
    print(f"written to: {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
