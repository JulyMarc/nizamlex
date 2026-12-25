"""Build the unsigned point-in-time versions of the VAT Law (NZML-084a) and the
BOE/ZATCA comparison report (NZML-086).

55 versions: 51 articles x 1, Articles 2 and 49 x 2. Output is unsigned input for
scripts/review_server.py; only the owner signs.
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / "parse"), str(ROOT / "src" / "pit"), str(ROOT / "src" / "validate")]
import vat_law_boe as law  # noqa: E402
from signing import canonicalise_body_ar, canonicalise_body_en  # noqa: E402
from pit_schema import validate_bundle  # noqa: E402

PIT = ROOT / "data" / "pit"
OUT = PIT / "sa-vat-law"
SITE_DATA = ROOT / "data" / "extracted" / "vat-law-m113.enriched.json"
AMENDING = {2: ("ev-00054", "RO-A638-1441"), 49: ("ev-00055", "RD-M52-1441")}
OLD_SUMMARY = {
    2: "Original text: the Tax is imposed on imports and supplies under the GCC Agreement, the Law and the "
       "Regulations. It states no rate of its own. Royal Order A/638 replaced the article: this sentence became paragraph 1, "
       "opening with \"Without prejudice to Paragraph (2)\", and a new paragraph 2 set the 15% standard rate.",
    49: "Original text: a person against whom a penalty decision was issued could appeal to the competent judicial "
        "body within thirty days of learning of it; otherwise the decision became final and could not be challenged "
        "before any other judicial body. Royal Decree M/52 replaced this with a right to object to any decision of the "
        "Authority under the working rules of the tax committees.",
}


SOURCE_NOTE = {
    2: "The words before the quotation marks are BOE's amendment note, not the wording of the order. The quoted text is "
       "ZATCA's consolidated text (PDF sha256 383a7e04f909, page 3). BOE's note gives the same text with one letter "
       "less: «نص الإعفاء» for «نص للإعفاء». The order itself has not been seen.",
}


def build() -> dict:
    boe, zatca = law.load_boe(), law.load_zatca()
    # BOE drops a letter in the old Article 49; Umm Al-Qura issue 4681, page 11, has the full word.
    if boe[49]["original"].count("العل به") != 1:
        raise SystemExit("Article 49: unexpected text")
    boe[49]["original"] = boe[49]["original"].replace("العل به", "العلم به")
    registry = json.loads((PIT / "instruments.json").read_text(encoding="utf-8"))["instruments"]
    ins = {i["instrument_id"]: i for i in registry}
    site = {a["article_number"]: a for a in json.loads(SITE_DATA.read_text(encoding="utf-8"))["articles"]}
    provisions, events, versions, rows = [], [], [], []

    # Replacement text is wrapped in « » so the schema check can tell it from the enacting clause.
    def event(event_id, instrument_id, pid, operation, quote):
        events.append({
            "event_id": event_id, "instrument_id": instrument_id, "provision_id": pid, "operation": operation,
            "amended_scope": "whole", "quoted_amendment_text_ar": quote, "extraction_method": "manual",
            "verified": False, "verified_by": None, "verified_at": None})

    def version(pid, instrument_id, event_id, body_ar, body_en, summary, until):
        start = ins[instrument_id]
        versions.append({
            "redaction_id": f"{pid}@{start['effective_from_gregorian']}", "provision_id": pid,
            "display_number": str(int(pid[-3:])),  # part of the signed payload
            "effective_from_hijri": start["effective_from_hijri"],
            "effective_from_gregorian": start["effective_from_gregorian"],
            "effective_to_hijri": None,
            "effective_to_gregorian": until,
            "body_ar": canonicalise_body_ar(body_ar), "body_en": body_en,
            "body_en_source": "sa-tax-ref:enriched" if body_en else None, "en_delta_summary": summary,
            "source_amendment_event_ids": [event_id],
            # Unsigned: the review tool sets "verified" when the owner signs.
            "coverage_status": "gap_unreconstructed",
            "has_transitional_rules": False, "transitional_note": "",
            "sha256_signed": None, "signed_at": None, "signed_by": None})

    for n, source in boe.items():
        pid = f"sa-vat-law:prov-{n:03d}"
        provisions.append({"provision_id": pid, "act_id": "sa-vat-law", "display_number": str(n),
                           "display_number_history": []})
        event(f"ev-{n:05d}", "RD-M113-1438", pid, "enact", f"«{source['original']}»")
        if n in law.AMENDED:
            event_id, instrument_id = AMENDING[n]
            boundary = date.fromisoformat(ins[instrument_id]["effective_from_gregorian"])
            version(pid, "RD-M113-1438", f"ev-{n:05d}", source["original"], None, OLD_SUMMARY[n],
                    (boundary - timedelta(days=1)).isoformat())
            # BOE misprints one letter in the amended Article 2; ZATCA's reading is used.
            current = site[n]["body_ar"] if n == 2 else source["amended"]
            event(event_id, instrument_id, pid, "replace",
                  f"{source['note'].split('بالنص الآتي:')[0]}بالنص الآتي: «{current}»")
            if n in SOURCE_NOTE:
                events[-1]["source_note"] = SOURCE_NOTE[n]
            version(pid, instrument_id, event_id, current, site[n]["body_en"], None, None)
        else:
            current = source["original"]
            version(pid, "RD-M113-1438", f"ev-{n:05d}", current, site[n]["body_en"], None, None)
        rows.append((n, law.compare(source["amended"] or source["original"], zatca[n]),
                     law.compare(current, site[n]["body_ar"])))
    return {"instruments": registry, "provisions": provisions, "amendment_events": events,
            "redactions": versions, "rows": rows}


def report(rows) -> str:
    names = {"same": "same", "order": "same letters; PDF layer has words out of order", "differs": "**differs**"}
    lines = ["# VAT Law M/113: BOE text against ZATCA text", "",
             f"Sources: BOE page sha256 `{law.BOE_SHA256[:12]}`, ZATCA PDF sha256 `{law.ZATCA_SHA256[:12]}`.",
             "Compared: letters (spelling variants folded), amounts, rates and cross-references. "
             "Not compared: punctuation, vowel signs, list numbering, spacing.", "",
             "| Article | BOE against ZATCA | BOE/ZATCA against our site text |", "|---:|---|---|"]
    lines += [f"| {n} | {names[a]} | {names[b]} |" for n, a, b in rows]
    lines += ["", "## For the owner", "",
              "- **Article 2 (current text).** BOE prints «مالم يرد نص الإعفاء», ZATCA «مالم يرد نص للإعفاء». One "
              "letter; ZATCA's reading is grammatical and is used.",
              "- **Article 49 (text before M/52).** BOE prints «من تاريخ العل به», a misprint for «العلم به» "
              "(from the date of learning of it). The gazette (issue 4681, page 11) has the full word and is followed.",
              "- **Article 49 date.** M/52 was published on 10 January 2020 (gazette issue 4813, checked by the "
              "owner).",
              "- **Corrected in our data before this comparison:** wrong words in Articles 3, 15, 22 and 48; chapter "
              "headings and footnote marks that had been left at the end of article texts; a truncated footnote in the "
              "English of Article 49.", ""]
    return "\n".join(lines)


def main() -> int:
    data = build()
    errors, _ = validate_bundle({k: v for k, v in data.items() if k != "rows"})
    if errors or len(data["redactions"]) != 55:
        raise SystemExit("\n".join(errors) or "expected 55 versions")
    if any(a == "differs" and n != 2 or b == "differs" for n, a, b in data["rows"]):
        raise SystemExit("unexpected difference between the sources")
    # Reviewed records are never rewritten; stop if the sources no longer give the same text.
    events_path = OUT / "amendment_events.json"
    on_disk = json.loads(events_path.read_text(encoding="utf-8"))["amendment_events"] if events_path.exists() else []
    reviewed = {e["event_id"]: e for e in on_disk if e["verified"]}
    signed, signed_files = {}, {}
    for path in (OUT / "redactions").glob("*/*.json"):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["sha256_signed"]:
            signed[record["redaction_id"]] = record["body_ar"]
            signed_files[record["redaction_id"]] = (path, record)
    drift = [r["redaction_id"] for r in data["redactions"] if signed.get(r["redaction_id"], r["body_ar"]) != r["body_ar"]]
    drift += [e["event_id"] for e in data["amendment_events"] if e["event_id"] in reviewed
              and e["quoted_amendment_text_ar"] != reviewed[e["event_id"]]["quoted_amendment_text_ar"]]
    if drift:
        raise SystemExit(f"rebuilt text differs from reviewed records: {drift}")
    data["amendment_events"] = [reviewed.get(e["event_id"], e) for e in data["amendment_events"]]

    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        path.write_text(text, encoding="utf-8")

    book = json.loads((PIT / "provisions.json").read_text(encoding="utf-8"))
    others = [p for p in book["provisions"] if p["act_id"] != "sa-vat-law"]
    write(PIT / "provisions.json", {**book, "provisions": data["provisions"] + others})
    write(OUT / "amendment_events.json",
          {"amendment_events": data["amendment_events"]})
    for r in data["redactions"]:
        if r["redaction_id"] in signed:
            # English is outside the signature (src/pit/signing.py), so it can be corrected later.
            path, record = signed_files[r["redaction_id"]]
            english = {"body_en": canonicalise_body_en(r["body_en"]), "en_delta_summary": r["en_delta_summary"]}
            if any(record[k] != v for k, v in english.items()):
                write(path, {**record, **english})
            continue
        write(OUT / "staging" / "proposed" / f"{r['redaction_id'].split(':', 1)[1]}.json", r)
    write(OUT / "comparison-boe-zatca.md", report(data["rows"]))
    print(f"{len(data['redactions'])} versions, {len(data['amendment_events'])} events")
    return 0


if __name__ == "__main__":
    sys.exit(main())
