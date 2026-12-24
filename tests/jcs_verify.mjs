// Third implementation of the signing recipe (RFC 8785 JSON, SHA-256), no shared code.
// Input: paths of signed version files. Prints one "redaction_id sha256" line per file.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

const jcs = (v) =>
  Array.isArray(v) ? `[${v.map(jcs).join(",")}]`
  : v !== null && typeof v === "object"
    ? `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${jcs(v[k])}`).join(",")}}`
    : JSON.stringify(v);

for (const path of process.argv.slice(2)) {
  const r = JSON.parse(readFileSync(path, "utf8"));
  const payload = {
    _recipe: "nizamlex-redaction-v1",
    redaction_id: r.redaction_id,
    provision_id: r.provision_id,
    effective_from_gregorian: r.effective_from_gregorian,
    body_ar: r.body_ar,
    coverage_status: r.coverage_status,
    has_transitional_rules: Boolean(r.has_transitional_rules),
    transitional_note: r.transitional_note || null,
    source_amendment_event_ids: [...new Set(r.source_amendment_event_ids)].sort(),
    display_number: r.display_number ?? null,
    signed_at: r.signed_at,
    signed_by: r.signed_by,
  };
  console.log(r.redaction_id, createHash("sha256").update(jcs(payload), "utf8").digest("hex"));
}
