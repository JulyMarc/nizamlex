"""Load verified_vat_decisions.jsonl (sa-tax-ref) and emit nizamlex decision data.

NZML-037 flip: replace 154 truncated-summary decisions with 543 verified
full-AR decisions. Each verified entry is:
  - SHA256-pinned to its source PDF in sa-tax-ref's raw archive
  - PDPL-redacted (pdpl_redactions_count field; mean 0, max 1 across 543)
  - data_status=VERIFIED_OFFICIAL
  - body_ar median 5.6 KB, max 58 KB

English body is empty in the source — we keep the `summary_en` field as
a short abstract and mark EN full-text as "not yet translated" until the
MT batch is approved (NZML-039).
"""
import json
import pathlib

SRC = pathlib.Path("/home/rumen/projects/sa-tax-ref/data/corpus/gstc/verified_vat_decisions.jsonl")
OUT = pathlib.Path(__file__).resolve().parents[2] / "data" / "extracted" / "gstc-verified-decisions.json"


def main() -> None:
    verified = [json.loads(ln) for ln in SRC.read_text().splitlines() if ln.strip()]
    kept = []
    skipped_pdpl = []
    for d in verified:
        if (d.get("pdpl_redactions_count") or 0) > 3:
            # Threshold: >3 redactions means structurally sensitive — hold in summary-mode.
            skipped_pdpl.append(d["decision_id"])
            continue
        kept.append({
            "id": d["decision_id"],
            "decision_number": d.get("decision_number"),
            "committee_level": d.get("committee_level"),
            "date": d.get("decision_date"),
            "outcome": d.get("outcome"),
            "topic_tags": d.get("topic_tags") or [],
            "appellate_principle": d.get("appellate_principle") or "",
            "summary_ar": d.get("summary_ar") or "",
            "summary_en": d.get("summary_en") or "",
            "body_ar": d.get("body_ar") or "",
            "default_act": d.get("default_act") or "",
            "source_url": d.get("source_url") or "",
            "sha256": d.get("sha256") or "",
            "local_path": d.get("local_path") or "",
            "retrieved_at_utc": d.get("retrieved_at_utc") or "",
            "pdpl_redactions_count": d.get("pdpl_redactions_count") or 0,
            "data_status": d.get("data_status") or "",
        })
    out = {
        "schema_version": 1,
        "source": "sa-tax-ref/data/corpus/gstc/verified_vat_decisions.jsonl",
        "kept": len(kept),
        "skipped_pdpl_over_threshold": len(skipped_pdpl),
        "skipped_ids": skipped_pdpl,
        "decisions": kept,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"wrote {OUT}")
    print(f"kept {len(kept)}, skipped {len(skipped_pdpl)}")


if __name__ == "__main__":
    main()
