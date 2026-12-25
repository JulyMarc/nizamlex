"""Build the unsigned point-in-time versions of the Excise Tax Law (Royal Decree M/86).

M/113 (1438H) replaced Articles 25 and 27, M/52 (1441H) replaced Article 27 again. The earlier
texts of these articles are in data/texts/sa-excise-law.earlier.ar.txt as `### article@start date`.
Output is unsigned; signing needs the owner's explicit instruction.

Usage: python3 src/pit/build_excise_law.py
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / d) for d in ("parse", "pit", "validate")]
import build_single_version_act as single  # noqa: E402
from apply_official_text import read_texts  # noqa: E402
from signing import canonicalise_body_ar  # noqa: E402

ACT = "sa-excise-law"
FIRST_EVENT = 13001
# instrument -> (Hijri start, Gregorian start). M/113 sets no start for its Excise clause, so publication counts.
START = {"RD-M86-1438": ("1438/09/16", "2017-06-11"), "RD-M113-1438": ("1438/11/05", "2017-07-28"),
         "RD-M52-1441": ("1441/05/15", "2020-01-10")}
AMENDED = {"25": ("RD-M86-1438", "RD-M113-1438"), "27": ("RD-M86-1438", "RD-M113-1438", "RD-M52-1441")}
SUMMARY = {
    ("25", "RD-M86-1438"):
        "First version. The three years for a repeated violation ran from the date of the Authority's decision "
        "establishing the violation. Under the current text they run from the date the earlier penalty decision became final.",
    ("27", "RD-M86-1438"):
        "First version. A person fined or otherwise penalised could appeal to the competent judicial authority within "
        "thirty days of learning of the decision; after that the decision became final.",
    ("27", "RD-M113-1438"):
        "A person fined or otherwise penalised could appeal to the competent judicial authority within thirty days of "
        "learning of the decision; after that the decision became final and could not be challenged before any other "
        "judicial body. The current text covers any decision of the Authority and refers to the rules of the tax committees.",
}


def build() -> dict:
    registry = json.loads((single.PIT / "instruments.json").read_text(encoding="utf-8"))["instruments"]
    site = {a["article_key"]: a for a in json.loads(
        (ROOT / "data" / "extracted" / f"{ACT}.phase2a.json").read_text(encoding="utf-8"))["articles"]}
    earlier = read_texts(f"{ACT}.earlier")
    provisions, events, versions = [], [], []
    for key, current_text in read_texts(ACT).items():
        pid = f"{ACT}:prov-{int(key):03d}"
        provisions.append({"provision_id": pid, "act_id": ACT, "display_number": key, "display_number_history": []})
        history = AMENDED.get(key, ("RD-M86-1438",))
        for k, instrument in enumerate(history):
            hijri, start = START[instrument]
            current = k == len(history) - 1
            body = canonicalise_body_ar(current_text if current else earlier[f"{key}@{start}"])
            until = None if current else (date.fromisoformat(START[history[k + 1]][1]) - timedelta(days=1)).isoformat()
            event_id = f"ev-{FIRST_EVENT + len(events):05d}"
            events.append({
                "event_id": event_id, "instrument_id": instrument, "provision_id": pid,
                "operation": "replace" if k else "enact", "amended_scope": "whole",
                "quoted_amendment_text_ar": f"«{body.strip()}»", "extraction_method": "manual",
                "verified": False, "verified_by": None, "verified_at": None})
            versions.append({
                "redaction_id": f"{pid}@{start}", "provision_id": pid, "display_number": key,
                "effective_from_hijri": hijri, "effective_from_gregorian": start,
                "effective_to_hijri": None, "effective_to_gregorian": until,
                "body_ar": body, "body_en": site[key]["body_en"] if current else None,
                "body_en_source": "site" if current else None,
                "en_delta_summary": None if current else SUMMARY[(key, instrument)],
                "source_amendment_event_ids": [event_id],
                "coverage_status": "gap_unreconstructed",  # the review tool sets "verified" on signing
                "has_transitional_rules": False, "transitional_note": "",
                "sha256_signed": None, "signed_at": None, "signed_by": None})
    return {"instruments": registry, "provisions": provisions, "amendment_events": events, "redactions": versions}


if __name__ == "__main__":
    sys.exit(single.save(ACT, build()))
