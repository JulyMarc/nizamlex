"""BiDi linters for Arabic legal text. Run on each article body before publishing.

9 patterns (5 from Fable, 4 from Neon):
  F1. Unmatched BiDi controls  (U+200E/F, 061C, 202A-E, 2066-9)
  F2. Mojibake sequences: Ø. Ù. Ã. (double-UTF-8 from PDF)
  F3. Tatweel runs (U+0640{2,}) and duplicated harakat
  F4. Arabic code point ratio in AR segment > 70% (filter out mostly-latin)
  F5. Arabic-Indic and ASCII digit mix in same number
  N1. Mismatched brackets `(` `)` and their presentation forms
  N2. Lam-alif reversal signatures (`اال`, `األ`, `اآل`, `اإل`, `الال`)
  N3. Presentation Forms U+FB50-FEFF
  N4. Numbering patterns like `\. \d+ :` (indicates reordering artifact)

Each function returns a list of findings; empty = clean.
"""
import re
from typing import Callable


BIDI_CONTROL_CHARS = "‎‏؜‪‫‬‭‮⁦⁧⁨⁩"
PRES_FORMS_RE = re.compile(r"[ﭐ-﻿]")
MOJIBAKE_RE = re.compile(r"[ØÙÃÂ]\.")
TATWEEL_RUN_RE = re.compile(r"ـ{2,}")
DOUBLE_HARAKAT_RE = re.compile(r"([ً-ْ])\1+")
# Common lam-alif reversal signatures seen in pdftotext -layout output
REVERSED_LAM_ALIF_RE = re.compile(r"(?:اال(?!م\b)|األ(?!‏)|اآل|اإل|الال)")
# The reordering hallmark: `. N :` or `N. ` when it should be at start
BROKEN_NUMBERING_RE = re.compile(r"\.\s+\d+\s*:")
# Arabic script codepoint range
ARABIC_RE = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿ]")


def lint_f1_bidi_controls(text: str) -> list[str]:
    """F1: Any BiDi control char is a red flag in a cleanly extracted article.

    Vision should never emit these; pdftotext does and we strip. If they slipped through,
    something is wrong.
    """
    findings = []
    for ch in text:
        if ch in BIDI_CONTROL_CHARS:
            findings.append(f"BiDi control U+{ord(ch):04X}")
    return findings[:3]


def lint_f2_mojibake(text: str) -> list[str]:
    hits = MOJIBAKE_RE.findall(text)
    return [f"mojibake pattern: {h}" for h in hits[:3]]


def lint_f3_tatweel_harakat(text: str) -> list[str]:
    findings = []
    for m in TATWEEL_RUN_RE.finditer(text):
        findings.append(f"tatweel run x{m.end() - m.start()} at offset {m.start()}")
    for m in DOUBLE_HARAKAT_RE.finditer(text):
        findings.append(f"doubled harakat at offset {m.start()}: {text[m.start():m.end()+3]!r}")
    return findings[:5]


def lint_f4_arabic_ratio(text: str) -> list[str]:
    stripped = re.sub(r"\s", "", text)
    if not stripped:
        return ["empty body"]
    arabic_chars = ARABIC_RE.findall(stripped)
    ratio = len(arabic_chars) / len(stripped)
    if ratio < 0.5:
        return [f"low Arabic ratio {ratio:.1%} (expected >70%)"]
    return []


def lint_f5_digit_mixing(text: str) -> list[str]:
    """F5: within a single number token, Arabic-Indic and ASCII digits shouldn't mix."""
    findings = []
    for m in re.finditer(r"[\d٠-٩]+", text):
        token = m.group()
        has_ascii = any(c.isdigit() and c in "0123456789" for c in token)
        has_arabic = any("٠" <= c <= "٩" for c in token)
        if has_ascii and has_arabic:
            findings.append(f"mixed digit script in {token!r}")
    return findings[:3]


def lint_n1_brackets(text: str) -> list[str]:
    opens = text.count("(") + text.count("﴾") + text.count("⟨")
    closes = text.count(")") + text.count("﴿") + text.count("⟩")
    if opens != closes:
        return [f"bracket imbalance: ( × {opens}  vs  ) × {closes}"]
    return []


def lint_n2_lam_alif_reversal(text: str) -> list[str]:
    hits = REVERSED_LAM_ALIF_RE.findall(text)
    if hits:
        return [f"possible lam-alif reversal: {hits[:5]}"]
    return []


def lint_n3_presentation_forms(text: str) -> list[str]:
    hits = PRES_FORMS_RE.findall(text)
    if hits:
        samples = list({c for c in hits})[:3]
        return [f"Arabic Presentation Forms present ({len(hits)} chars, e.g. {samples})"]
    return []


def lint_n4_broken_numbering(text: str) -> list[str]:
    hits = BROKEN_NUMBERING_RE.findall(text)
    if hits:
        return [f"broken numbering pattern (reorder artifact): {hits[:3]}"]
    return []


LINTERS: dict[str, Callable[[str], list[str]]] = {
    "F1_bidi_controls": lint_f1_bidi_controls,
    "F2_mojibake": lint_f2_mojibake,
    "F3_tatweel_harakat": lint_f3_tatweel_harakat,
    "F4_arabic_ratio": lint_f4_arabic_ratio,
    "F5_digit_mixing": lint_f5_digit_mixing,
    "N1_brackets": lint_n1_brackets,
    "N2_lam_alif_reversal": lint_n2_lam_alif_reversal,
    "N3_presentation_forms": lint_n3_presentation_forms,
    "N4_broken_numbering": lint_n4_broken_numbering,
}


def lint_article(ar_text: str) -> dict[str, list[str]]:
    findings: dict[str, list[str]] = {}
    for name, fn in LINTERS.items():
        result = fn(ar_text)
        if result:
            findings[name] = result
    return findings


if __name__ == "__main__":
    import json
    import sys
    from pathlib import Path

    ROOT = Path(__file__).resolve().parents[2]
    enriched = json.loads((ROOT / "data" / "extracted" / "vat-law-m113.enriched.json").read_text())
    articles = enriched["articles"]
    total_flags = 0
    report = []
    for a in articles:
        n = a["article_number"]
        findings = lint_article(a["body_ar"])
        if findings:
            total_flags += 1
            report.append({"article": n, "findings": findings})
            print(f"art {n:>2}:")
            for check, items in findings.items():
                print(f"  {check}: {items}")
    print(f"\n{'=' * 60}")
    print(f"Articles with findings: {total_flags}/{len(articles)}")
    print(f"Clean: {len(articles) - total_flags}")

    out = ROOT / "data" / "validated" / "vat-law-m113.bidi-linters.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"wrote {out}")
