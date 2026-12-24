#!/usr/bin/env python3
"""Translate the VAT Implementing Regulations (tenth edition) from the parsed Arabic.

Each article is accepted only if the English keeps the same number of paragraphs,
the same item labels and the same figures as the Arabic. Accepted articles are
appended to a JSONL file, so a rerun only sends what is missing. The cost of
every call is logged, including failed ones.
"""
import argparse
import collections
import json
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "parse"))
import vat_ir_tenth_edition as source  # noqa: E402

OUT_DIR = ROOT / "data" / "extracted" / "vat-ir-en"
OUT = ROOT / "data" / "translations" / "vat-ir-tenth-edition.en.jsonl"  # tracked in git; three lines fixed after review
LOG = OUT_DIR / "calls.jsonl"
MODEL = "claude-opus-5-6"
BATCH_CHARS = 9000
LATIN = dict(zip(["أ", "ب", "ج", "د", "هـ", "و", "ز", "ح", "ط", "ي", "ك", "ل", "م", "ن"], "abcdefghijklmn"))
LOCK = threading.Lock()

PROMPT = """Translate these articles of the Saudi VAT Implementing Regulations from Arabic into English.
Work only from the text below; do not use tools.

Rules:
- Translate completely and literally enough for legal use. Do not summarise, explain or correct the law.
- Each Arabic line is one paragraph. Output exactly one English line per Arabic line, in the same order.
- Keep item labels at the start of a line: "1-" becomes "1.", "1)" stays "1)", and letters become
  أ=a) ب=b) ج=c) د=d) هـ=e) و=f) ز=g) ح=h) ط=i) ي=j) ك=k) ل=l). A line without a label stays without one.
  References to such letters inside the text change the same way: (ب) becomes (b).
- Write every figure that is a digit in the Arabic as a digit in the English, e.g. "ثلاثين (30) يومًا" = "thirty (30) days".
- Terms: الهيئة = the Authority; النظام = the Law; الاتفاقية = the Agreement; اللائحة = the Regulations;
  الشخص الخاضع للضريبة = Taxable Person; المملكة = the Kingdom; دولة عضو = Member State; دول المجلس = Council States;
  ضريبة المدخلات = Input Tax; ضريبة المخرجات = Output Tax; المقابل = Consideration; الإقرار الضريبي = Tax Return;
  الفترة الضريبية = Tax Period; نسبة الصفر = zero rate; القيمة السوقية العادلة = Fair Market Value;
  الأوضاع المعلقة للرسوم الجمركية = customs duty suspension arrangements; المحافظ = the Governor;
  المادة الثالثة والخمسون = Article 53 (always write article numbers as digits).
- "TITLE:" is followed by the translated title; leave it empty if the Arabic title is empty.

Output format, for every article, nothing else:
=== KEY
TITLE: ...
body lines

Articles:

"""


def label(line: str) -> str:
    m = re.match(r"(\d{1,2})[-.]", line)
    if m:
        return m[1] + "."
    m = re.match(r"(\d{1,2}|[a-n]|هـ|[أ-ي])\)", line)
    return LATIN.get(m[1], m[1]) + ")" if m else ""


def problems(ar: str, en: str) -> list[str]:
    a, b = ar.split("\n"), en.split("\n")
    out = []
    if len(a) != len(b):
        return [f"paragraphs {len(a)} != {len(b)}"]
    for i, (x, y) in enumerate(zip(a, b)):
        if label(x) != label(y):
            out.append(f"line {i}: label {label(x)!r} != {label(y)!r}")
        figures = lambda s: collections.Counter(re.findall(r"\d+", s))
        missing = figures(x) - figures(y)
        if missing:
            out.append(f"line {i}: figures missing {dict(missing)}")
        if re.search(r"[\u0600-\u06ff]", y):
            out.append(f"line {i}: Arabic left in English")
        if len(y) < 0.7 * len(x):
            out.append(f"line {i}: suspiciously short")
    return out


def run_batch(keys: list[str], articles: dict) -> None:
    text = "\n\n".join(f"=== {k}\nTITLE: {articles[k]['title']}\n{articles[k]['body']}" for k in keys)
    started = time.time()
    p = subprocess.run(["claude", "--print", "--model", MODEL, "--output-format", "json", "--input-format", "text",
                        "--tools", ""], input=PROMPT + text, capture_output=True, text=True, timeout=900, cwd=OUT_DIR)
    try:
        reply = json.loads(p.stdout)
    except json.JSONDecodeError:
        reply = {"is_error": True, "result": (p.stderr or p.stdout)[:500]}
    rows, issues = [], {}
    if not reply.get("is_error"):
        for block in re.split(r"(?m)^=== ", reply.get("result") or "")[1:]:
            head, _, rest = block.partition("\n")
            key = head.strip()
            title, _, body = rest.partition("\n")
            if key not in keys:
                continue
            body = "\n".join(l.strip() for l in body.strip().split("\n") if l.strip())
            bad = problems(articles[key]["body"], body)
            if bad:
                issues[key] = {"problems": bad, "body": body}
            else:
                rows.append({"key": key, "title_en": title.removeprefix("TITLE:").strip(), "body_en": body})
    with LOCK:
        with OUT.open("a", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"keys": keys, "accepted": [r["key"] for r in rows], "issues": issues,
                                "cost_usd": reply.get("total_cost_usd"), "seconds": round(time.time() - started),
                                "error": reply.get("result") if reply.get("is_error") else None},
                               ensure_ascii=False) + "\n")
    print(keys, "accepted", len(rows), "cost", reply.get("total_cost_usd"),
          {k: v["problems"] for k, v in issues.items()}, reply.get("result") if reply.get("is_error") else "", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keys", help="comma-separated article keys; default: all missing")
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()
    OUT_DIR.mkdir(exist_ok=True)
    articles = source.parse()
    done = {json.loads(l)["key"] for l in OUT.read_text(encoding="utf-8").splitlines()} if OUT.exists() else set()
    todo = [k for k in (args.keys.split(",") if args.keys else articles) if k not in done]
    batches, size = [], BATCH_CHARS + 1
    for k in todo:
        n = len(articles[k]["body"])
        if size + n > BATCH_CHARS:
            batches.append([])
            size = 0
        batches[-1].append(k)
        size += n
    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(lambda b: run_batch(b, articles), batches))
    done = {json.loads(l)["key"] for l in OUT.read_text(encoding="utf-8").splitlines()} if OUT.exists() else set()
    missing = [k for k in articles if k not in done]
    print("missing:", missing)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
