"""Build the unsigned point-in-time versions of the VAT Law (NZML-084a) and the
BOE/ZATCA comparison report (NZML-086).

55 versions: 51 articles x 1, Articles 2 and 49 x 2. Output is unsigned input for
scripts/review_server.py; only the owner signs. Both versions of Article 49 go to
staging/held/, which the review tool does not read, because their boundary date
(M/52, 6 or 10 January 2020) still has to be checked in the gazette.
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / "parse"), str(ROOT / "src" / "pit"), str(ROOT / "src" / "validate")]
import vat_law_boe as law  # noqa: E402
from signing import canonicalise_body_ar  # noqa: E402
from pit_schema import validate_bundle  # noqa: E402

PIT = ROOT / "data" / "pit"
OUT = PIT / "sa-vat-law"
SITE_DATA = ROOT / "data" / "extracted" / "vat-law-m113.enriched.json"
AMENDING = {2: ("ev-00054", "RO-A638-1441"), 49: ("ev-00055", "RD-M52-1441")}
HELD = {49}
OLD_SUMMARY = {
    2: "Original text: the Tax is imposed on imports and supplies under the GCC Agreement, the Law and the "
       "Regulations. It states no rate of its own. Royal Order A/638 added the 15% standard rate as paragraph 2.",
    49: "Original text: a person penalised by a decision could appeal to the competent judicial body within thirty "
        "days, after which the decision became final. Royal Decree M/52 replaced this with objection under the "
        "rules of the tax committees.",
}


def build() -> dict:
    boe, zatca = law.load_boe(), law.load_zatca()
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
            event(event_id, instrument_id, pid, "replace",
                  f"{source['note'].split('بالنص الآتي:')[0]}بالنص الآتي: «{source['amended']}»")
            # BOE misprints one letter in the amended Article 2; ZATCA's reading is used.
            current = site[n]["body_ar"] if n == 2 else source["amended"]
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
              "- **Article 49 (text before M/52).** BOE prints «من تاريخ العل به», an evident misprint for «العلم به» "
              "(from the date of learning of it). ZATCA does not publish the old text, so it is kept as printed.",
              "- **Article 49 date.** M/52 was published on 6 or 10 January 2020; both versions are held until the "
              "gazette issue is checked.",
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
    if any((OUT / "redactions").glob("*/*.json")) or (
            (OUT / "amendment_events.json").exists()
            and any(e["verified"] for e in json.loads((OUT / "amendment_events.json").read_text())["amendment_events"])):
        raise SystemExit("reviewed records exist: this builder must not overwrite them")

    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        path.write_text(text, encoding="utf-8")

    held = {f"sa-vat-law:prov-{n:03d}" for n in HELD}
    write(PIT / "provisions.json", {"provisions": data["provisions"]})
    write(OUT / "amendment_events.json",
          {"amendment_events": [e for e in data["amendment_events"] if e["provision_id"] not in held]})
    write(OUT / "staging" / "held" / "amendment_events.json",
          {"amendment_events": [e for e in data["amendment_events"] if e["provision_id"] in held]})
    for r in data["redactions"]:
        folder = "held" if r["provision_id"] in held else "proposed"
        write(OUT / "staging" / folder / f"{r['redaction_id'].split(':', 1)[1]}.json", r)
    write(OUT / "comparison-boe-zatca.md", report(data["rows"]))
    print(f"{len(data['redactions'])} versions, {len(data['amendment_events'])} events")
    return 0


if __name__ == "__main__":
    sys.exit(main())
