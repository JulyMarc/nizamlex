"""Build the unsigned point-in-time versions of the E-Invoicing Resolution (NZML-102).

Three editions: Governor Decision 19821 (2021) enacted the text, 62738 (2022) and 63631 (2023)
amended it. A clause or annex gets a new version only when its letters changed. Output is
unsigned; signing needs the owner's explicit instruction.

Usage: python3 src/pit/build_einvoicing_res.py
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / d) for d in ("parse", "pit", "validate")]
import build_single_version_act as single  # noqa: E402
from apply_official_text import letters, read_texts  # noqa: E402
from signing import canonicalise_body_ar  # noqa: E402

ACT = "sa-einvoicing-res"
EDITIONS = (("GD-19821-1442", f"{ACT}.2021"), ("GD-62738-1443", f"{ACT}.2022"), ("GD-63631-1444", ACT))
FIRST_EVENT = 12001
AMENDING_CLAUSE = ("تعديل الضوابط والمتطلبات والمواصفات الفنية والقواعد الإجرائية اللازمة لتنفيذ أحكام لائحة الفوترة "
                   "الإلكترونية، الصادرة بالقرار الإداري رقم (19821) وتاريخ 15/10/1442هـ، وفقاً للصيغة المرافقة: ")
# Clause 5: the 2021 text has «السادسة والستين», later editions «السادسة والستون». Same meaning, no new version.
SPELLING_ONLY = {("5", "GD-62738-1443")}
SUMMARY = {
    ("1", "GD-19821-1442"):
        "First version. The current text adds one condition to paragraph 3: input VAT may be deducted only on invoices and "
        "notes that ZATCA has cleared or received through system integration, from a date to be set by a later decision "
        "of the Governor. The rest is the same.",
    ("3", "GD-19821-1442"):
        "First version. The current text adds to paragraph 2(d)(2) that the API is the one specified by the Authority and "
        "published on its website. The rest is the same.",
    ("annex1", "GD-19821-1442"):
        "First version. Phase Two was to be introduced in stages from 1 January 2023, but the tables gave only that date; "
        "the current tables tie the Phase Two requirements to the taxpayer groups and dates announced by the Authority. "
        "The current text also requires the timestamp in the Phase Two QR code to follow "
        "ISO 8601. The other requirements are the same.",
    ("annex2", "GD-19821-1442"):
        "First version of the field tables, without the integration waves for fields due from 1 January 2023. Main "
        "differences from the 2022 text. "
        "Both invoices: the supplier's VAT number (4.3) was conditional, not mandatory; the additional supplier "
        "identifiers had no order of priority. "
        "Tax invoice: self-billing and third-party billing were one field (1.2); third-party billing and special "
        "transaction types had to be shown on the invoice from 4 December 2021, while the 2022 text does not require "
        "showing them and applies them from 2023; the VAT group number was a separate field (4.4 and 5.4); the customer's additional identifiers were "
        "not limited to customers without VAT registration; supplier bank details (9.3) were conditional, not optional; the cryptographic "
        "stamp was not listed as a field. "
        "Simplified invoice: the same change for third-party billing and special transaction types; there were no fields for the supply date, order references or special tax treatment, so "
        "later fields had other numbers; the customer name (5.1) was required only for private healthcare and education; the taxable amount (7.3) was optional, not conditional; the total excluding VAT per line (6.7) was due from 4 December 2021. "
        "Credit and debit notes: the invoice type was a separate field, and the time of issue was not listed.",
    ("annex2", "GD-62738-1443"):
        "The 2023 decision added eight fields to both invoice tables, due from 1 January 2023 according to the integration "
        "waves: additional charges per line (7.12), prepayments (7.13 to 7.15), additional charges per invoice (8.6), "
        "adjusted prepayment (8.7), rounding (8.8) and amount due (8.9). The tables for credit and debit notes refer to "
        "the longer lists. This earlier text has none of these fields; the rest is the same.",
}


def provision_id(key: str) -> str:
    return f"{ACT}:prov-{int(key):03d}" if key.isdigit() else f"{ACT}:prov-{key}"


def build(act_id: str = ACT) -> dict:
    registry = json.loads((single.PIT / "instruments.json").read_text(encoding="utf-8"))["instruments"]
    ins = {i["instrument_id"]: i for i in registry}
    site = {a["article_key"]: a for a in json.loads(
        (ROOT / "data" / "extracted" / f"{ACT}.phase2a.json").read_text(encoding="utf-8"))["articles"]}
    texts = [(instrument, read_texts(name)) for instrument, name in EDITIONS]
    if len({tuple(t) for _, t in texts}) != 1:
        raise SystemExit("the editions do not have the same clauses and annexes")
    provisions, events, versions = [], [], []
    for key in texts[-1][1]:
        pid = provision_id(key)
        provisions.append({"provision_id": pid, "act_id": ACT, "display_number": key, "display_number_history": []})
        history: list[tuple[str, str]] = []  # (instrument that introduced the text, text)
        for instrument, edition in texts:
            if history and (letters(edition[key]) == letters(history[-1][1]) or (key, instrument) in SPELLING_ONLY):
                history[-1] = (history[-1][0], edition[key])  # same letters: keep the latest punctuation
            else:
                history.append((instrument, edition[key]))
        for k, (instrument, text) in enumerate(history):
            start, body = ins[instrument], canonicalise_body_ar(text)
            current = k == len(history) - 1
            event_id = f"ev-{FIRST_EVENT + len(events):05d}"
            events.append({
                "event_id": event_id, "instrument_id": instrument, "provision_id": pid,
                "operation": "replace" if k else "enact", "amended_scope": "whole",
                "quoted_amendment_text_ar": f"{AMENDING_CLAUSE if k else ''}«{body.strip()}»",
                "extraction_method": "manual", "verified": False, "verified_by": None, "verified_at": None})
            until = None if current else (date.fromisoformat(
                ins[history[k + 1][0]]["effective_from_gregorian"]) - timedelta(days=1)).isoformat()
            versions.append({
                "redaction_id": f"{pid}@{start['effective_from_gregorian']}", "provision_id": pid, "display_number": key,
                "effective_from_hijri": start["effective_from_hijri"],
                "effective_from_gregorian": start["effective_from_gregorian"],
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
