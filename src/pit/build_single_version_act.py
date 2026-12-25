"""Build unsigned point-in-time versions of an act whose text never changed.

One version and one enacting event per article, from data/texts/<act>.ar.txt.
Signed records are never rewritten; the build stops if a source text drifts from them.

Usage: python3 src/pit/build_single_version_act.py sa-einvoicing-reg
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / d) for d in ("parse", "pit", "validate")]
from apply_official_text import read_texts  # noqa: E402
from pit_schema import validate_bundle  # noqa: E402
from signing import canonicalise_body_ar  # noqa: E402

PIT = ROOT / "data" / "pit"
# act -> (enacting instrument, first event number)
ACTS = {"sa-einvoicing-reg": ("BR-2-6-20-1442", 10001), "gcc-vat-agreement": ("RD-M51-1438", 11001),
        "sa-rett-law": ("RD-M84-1446", 14001), "sa-rett-ir": ("BR-01-03-25-1446", 14101),
        "sa-gstc-committee-rules": ("RO-25711-1445", 15001), "sa-gstc-rules": ("BR-05-02-24-1445", 15101)}


def build(act_id: str) -> dict:
    instrument_id, first = ACTS[act_id]
    registry = json.loads((PIT / "instruments.json").read_text(encoding="utf-8"))["instruments"]
    start = next(i for i in registry if i["instrument_id"] == instrument_id)
    site = {a["article_key"]: a for a in json.loads(
        (ROOT / "data" / "extracted" / f"{act_id}.phase2a.json").read_text(encoding="utf-8"))["articles"]}
    provisions, events, versions = [], [], []
    for k, (key, text) in enumerate(read_texts(act_id).items()):
        pid, event_id = f"{act_id}:prov-{int(key):03d}", f"ev-{first + k:05d}"
        body = canonicalise_body_ar(text)
        provisions.append({"provision_id": pid, "act_id": act_id, "display_number": key, "display_number_history": []})
        events.append({
            "event_id": event_id, "instrument_id": instrument_id, "provision_id": pid, "operation": "enact",
            "amended_scope": "whole", "quoted_amendment_text_ar": f"«{body.strip()}»", "extraction_method": "manual",
            "verified": False, "verified_by": None, "verified_at": None})
        versions.append({
            "redaction_id": f"{pid}@{start['effective_from_gregorian']}", "provision_id": pid, "display_number": key,
            "effective_from_hijri": start["effective_from_hijri"],
            "effective_from_gregorian": start["effective_from_gregorian"],
            "effective_to_hijri": None, "effective_to_gregorian": None,
            "body_ar": body, "body_en": site[key]["body_en"], "body_en_source": "site", "en_delta_summary": None,
            "source_amendment_event_ids": [event_id],
            "coverage_status": "gap_unreconstructed",  # the review tool sets "verified" on signing
            "has_transitional_rules": False, "transitional_note": "",
            "sha256_signed": None, "signed_at": None, "signed_by": None})
    return {"instruments": registry, "provisions": provisions, "amendment_events": events, "redactions": versions}


def save(act_id: str, data: dict) -> int:
    """Validate the bundle and write everything that is not signed yet."""
    errors, _ = validate_bundle(data)
    if errors:
        raise SystemExit("\n".join(errors))
    out = PIT / act_id
    events_path = out / "amendment_events.json"
    on_disk = json.loads(events_path.read_text(encoding="utf-8"))["amendment_events"] if events_path.exists() else []
    reviewed = {e["event_id"]: e for e in on_disk if e["verified"]}
    signed = {}
    for path in (out / "redactions").rglob("*.json"):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["sha256_signed"]:
            signed[record["redaction_id"]] = record["body_ar"]
    drift = [r["redaction_id"] for r in data["redactions"] if signed.get(r["redaction_id"], r["body_ar"]) != r["body_ar"]]
    if drift:
        raise SystemExit(f"rebuilt text differs from signed records: {drift}")

    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    provisions_path = PIT / "provisions.json"
    book = json.loads(provisions_path.read_text(encoding="utf-8"))
    book["provisions"] = [p for p in book["provisions"] if p["act_id"] != act_id] + data["provisions"]
    write(provisions_path, book)
    write(events_path, {"amendment_events": [reviewed.get(e["event_id"], e) for e in data["amendment_events"]]})
    proposed = out / "staging" / "proposed"
    for path in proposed.glob("*.json"):  # unsigned leftovers of an earlier build, for example with other dates
        if json.loads(path.read_text(encoding="utf-8"))["redaction_id"] not in signed:
            path.unlink()
    for r in data["redactions"]:
        if r["redaction_id"] not in signed:
            write(proposed / f"{r['redaction_id'].split(':', 1)[1]}.json", r)
    print(f"{act_id}: {len(data['redactions'])} versions, {len(signed)} signed")
    return 0


if __name__ == "__main__":
    sys.exit(save(sys.argv[1], build(sys.argv[1])))
