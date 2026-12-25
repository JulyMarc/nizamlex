"""Build the unsigned point-in-time versions of the VAT Implementing Regulations (Board Resolution 3839).

Texts: data/texts/sa-vat-ir.ar.txt (current) and sa-vat-ir.earlier.ar.txt (`### article@group`), both written by
src/parse/vat_ir_history/earlier_texts.py. The start dates come from data/pit/instruments.json.
Output is unsigned; signing needs the owner's explicit instruction.

Usage: python3 src/pit/build_vat_ir.py
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / d) for d in ("parse", "pit", "validate")]
import build_single_version_act as single  # noqa: E402
from apply_official_text import VAT_IR_GROUPS, read_texts  # noqa: E402
from signing import canonicalise_body_ar  # noqa: E402
from vat_ir_summaries import SUMMARY  # noqa: E402

ACT = "sa-vat-ir"
FIRST_EVENT = 16001
# Versions made by another resolution than their group, or by two resolutions with one start date.
MADE_BY = {**{(k, "2018-00"): ("BR-3839-1438", "BR-2-4-17-1439") for k in ("8", "53", "63")},
           ("9", "2020-07"): ("BR-7-2-20-1441", "BR-2-3-20-1441"), ("79", "2020-07"): ("BR-2-3-20-1441",)}
TRANSITIONAL = {("47", "2025-04"): "Paragraph 3 (marketplaces and unregistered resident suppliers) applies from 1 January 2026."}


def build() -> dict:
    registry = json.loads((single.PIT / "instruments.json").read_text(encoding="utf-8"))["instruments"]
    start = {i["instrument_id"]: (i["effective_from_hijri"], i["effective_from_gregorian"]) for i in registry}
    site = {a["article_key"]: a for a in json.loads(
        (ROOT / "data" / "extracted" / f"{ACT}.phase2a.json").read_text(encoding="utf-8"))["articles"]}
    began = json.loads((ROOT / "data" / "texts" / "vat-ir-history" / "current-text-starts.json").read_text(encoding="utf-8"))
    earlier: dict[str, list] = {}
    for name, text in read_texts(f"{ACT}.earlier").items():
        key, group = name.split("@")
        earlier.setdefault(key, []).append((group, text))
    provisions, events, versions = [], [], []
    for key, current_text in read_texts(ACT).items():
        pid = f"{ACT}:prov-{int(key):03d}" if key.isdigit() else f"{ACT}:prov-{key}"
        provisions.append({"provision_id": pid, "act_id": ACT, "display_number": key, "display_number_history": []})
        history = [*earlier.get(key, []), (began[key], current_text)]
        for k, (group, text) in enumerate(history):
            hijri, since = start[VAT_IR_GROUPS[group]]
            current = k == len(history) - 1
            body = canonicalise_body_ar(text)
            until = None if current else (
                date.fromisoformat(start[VAT_IR_GROUPS[history[k + 1][0]]][1]) - timedelta(days=1)).isoformat()
            sources = []
            for n, instrument in enumerate(MADE_BY.get((key, group), (VAT_IR_GROUPS[group],))):
                sources.append(f"ev-{FIRST_EVENT + len(events):05d}")
                events.append({
                    "event_id": sources[-1], "instrument_id": instrument, "provision_id": pid,
                    "operation": "replace" if k or n else "enact", "amended_scope": "whole",
                    "quoted_amendment_text_ar": f"«{body.strip()}»", "extraction_method": "manual",
                    "verified": False, "verified_by": None, "verified_at": None})
            note = TRANSITIONAL.get((key, group), "")
            versions.append({
                "redaction_id": f"{pid}@{since}", "provision_id": pid, "display_number": key,
                "effective_from_hijri": hijri, "effective_from_gregorian": since,
                "effective_to_hijri": None, "effective_to_gregorian": until,
                "body_ar": body, "body_en": site[key]["body_en"] if current else None,
                "body_en_source": "site" if current else None,
                "en_delta_summary": None if current else SUMMARY[(key, group)],
                "source_amendment_event_ids": sources,
                "coverage_status": "gap_unreconstructed",  # the review tool sets "verified" on signing
                "has_transitional_rules": bool(note), "transitional_note": note,
                "sha256_signed": None, "signed_at": None, "signed_by": None})
    return {"instruments": registry, "provisions": provisions, "amendment_events": events, "redactions": versions}


if __name__ == "__main__":
    sys.exit(single.save(ACT, build()))
