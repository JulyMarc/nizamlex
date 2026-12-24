# Point-in-Time data layout (NZML-080)

Schema v2 for the PIT Pivot v2 Pathfinder 1a onward. Specified in Master
Plan v2 §Data model v2 (`docs/pit-pivot-master-plan-v2-2026-12-23.md`).
Validator: `src/validate/pit_schema.py`. Tests: `tests/test_pit_schema.py`.

## Layout

```
data/pit/
├── README.md             — this file
├── schema/               — JSON Schema definitions
│   ├── instruments.schema.json
│   ├── provisions.schema.json
│   ├── amendment_events.schema.json
│   ├── redactions.schema.json
│   ├── act_successions.schema.json
│   ├── circular_bindings.schema.json
│   ├── decision_provision_bindings.schema.json
│   └── adjudications.schema.json          — one line of adjudications.jsonl
├── fixtures/             — minimal valid examples for each entity
│   ├── instruments.example.json
│   ├── provisions.example.json
│   ├── amendment_events.example.json
│   ├── redactions.example.json
│   ├── act_successions.example.json
│   ├── circular_bindings.example.json
│   ├── decision_provision_bindings.example.json
│   └── adjudications.example.jsonl        — 7 lines covering every record_type
├── acts.json             — canonical act_id registry (NZML-080 round-6 C2 fix)
├── instruments.json      — GLOBAL registry (cross-act), populated by NZML-083 G1
├── provisions.json       — opaque provision_id registry (populated by NZML-083)
├── amendment_events.json — immutable ledger (populated by NZML-085)
├── act_successions.json  — whole-act replacements
├── circular_bindings.json — ZATCA circulars (NZML-083 1b)
├── decision_provision_bindings.json — main moat, NZML-087p pilot subset
├── adjudications.jsonl   — G6 review ledger, append-only; created lazily
│                             on first write by scripts/review_server.py.
│                             Polymorphic envelope (§3.5 of design doc).
└── <act_id>/             — per-act derived views
    └── redactions/       — one JSON per redaction, named WITHOUT the
                              `<act_id>:` prefix (just `prov-002@2020-07-01.json`)
                              to avoid literal colons breaking Windows / macOS
                              Finder / Git-for-Windows (NZML-080 round-6 H3 fix)
```

## Entities

### instruments (GLOBAL, not per-act)

Every amending instrument lives here once. Effects on multiple acts
captured via `effects[].act_id` (M/113 both enacts sa-vat-law AND amends
sa-cit-law Art 67 — verified in every GSTC decision's legal-basis
recital).

Fields:
- `instrument_id` — stable identifier (e.g. `RD-M113-1438`, `RO-A638-1441`).
- `kind` — enum: `royal_decree | royal_order | com_resolution |
  ministerial_resolution | board_resolution | governor_decision | circular`.
  **A/638 (VAT 5%→15%) is a `royal_order`, not `royal_decree`** — the
  pathfinder's own 5%→15% hike would fail G1 registration without this.
- `decree_number` — human-readable (`"M/113"`, `"A/638"`, `"6-02-21"`).
- `hijri_date` / `gregorian_date` — when the instrument was signed.
- `gazette.{uqn_issue_no, pub_date_hijri, pub_date_gregorian}` —
  Umm Al-Qura publication bibliographic.
- `effective_from_hijri` / `effective_from_gregorian` —
  legal start. Often ≠ hijri_date.
- `effective_to` — usually null; set when sunsetted.
- `is_retroactive` + `applicability_note` — for retroactive /
  fiscal-year-based effective rules.
- `source_pdf_sha256` — SHA-256 of archived gazette scan.
- `source_url` — primary-source URL.
- `effects` — list of `{act_id, kind, provision_ids}`, where `kind ∈
  {enacts, amends, repeals, supersedes}` and `provision_ids` is empty
  when the effect is act-wide (omnibus renamings) or populated when
  specific provisions are known.
- `is_landmark_en` — NZML-082 Option C: when true, redactions produced
  by this instrument carry full verified `body_en`. Default false.
- `landmark_reason` — prose justification (e.g.
  `"VAT 5%→15% rate change; cross-border practitioner lookup"`).

### provisions

```yaml
provision_id: sa-vat-law:prov-002
act_id: sa-vat-law
display_number: "2"
display_number_history: []
```

Key by permanent opaque `provision_id`, not by `article_number`.
Numbers change with renumbering (bis articles, etc.); `provision_id`
doesn't.

### amendment_events (ledger with provenance)

One row per `(instrument_id, provision_id, operation)`. Fields:
`event_id`, `instrument_id`, `provision_id`, `operation` (replace |
insert | delete | renumber), `amended_scope` (whole | para:1 |
def:worker | ...), `quoted_amendment_text_ar` (verbatim Umm Al-Qura
quote), plus provenance (NZML-080 round-6 §5):

- `extraction_method` — `haiku_v1 | sonnet_v1 | opus_v1 | manual | pdftotext_v1`.
- `verified` — `false` for Haiku/Sonnet-proposed, `true` only after
  G6 review sign-off via NZML-081 tool. **Verified=false events do not
  promote into canonical redactions.**
- `verified_by` / `verified_at` — required when `verified: true`.

This distinction between proposed-and-unverified vs owner-signed is
critical: without it, Haiku extractions written into an "immutable
ledger" by policy would make wrong extractions permanent.

### redactions (materialized snapshots)

One row per `(provision_id, effective_from)`. `redaction_id` =
`<provision_id>@<effective_from_iso>`. Fields documented in Master
Plan v2 §Data model v2. Critical invariants:

1. **Monotonic**: `effective_from` intervals per `provision_id` are
   strictly increasing with zero unintended overlaps.
2. **Bilingual policy**: `body_ar` required. `body_en` is null unless
   this redaction is the latest OR produced by an instrument flagged
   `is_landmark_en: true` (per NZML-082). When `body_en` is null,
   `en_delta_summary` must be present.
3. **Coverage status**: enum `verified | gap_unreconstructed |
   not_yet_enacted | repealed`. Only `verified` reaches the
   production SEO surface; `gap_unreconstructed` renders a gap banner
   per Master Plan v2 §6 abstention.
4. **Transitional flag**: when `has_transitional_rules: true`, the
   `transitional_note` field must be non-empty (text, not just a bool).
5. **Signature**: once `sha256_signed` is present, the redaction is
   read-only. The G6 review tool (NZML-081) is the only writer.

### act_successions

MR 2216 → MR 1007 (Zakat IR); A/84 → M/84 (RETT). Not amendments —
whole-act replacements. `article_correspondence` maps old → new
`provision_id`.

### circular_bindings (NEW in v2)

ZATCA circulars and interpretive agency positions. They **do not
produce new redactions** — keeping them in a separate entity protects
the G2 convergence gate (which asserts final redaction = regulator
consolidation text). Fields: `circular_id`, `provision_id`,
`effective_from`, `effective_to`, `summary_en` / `summary_ar`,
`source_url`.

### adjudications (NEW — G6 review ledger, NZML-081)

Append-only JSONL. One line = one reviewer action (verify an
amendment_event, sign a redaction, reject, revoke, skip). Polymorphic
envelope keyed on `record_type` so NZML-087p `decision_binding` records
plug in without a schema migration.

Written exclusively by:
- `scripts/review_server.py` (events + redactions)
- `scripts/revoke_adjudication.py` (revocations)

NEVER hand-edited. Recovery: `docs/g6-adjudication-recovery.md`.

Key fields: `schema_version` (always 1), `adjudication_id`
(`adj-NNNNNNNN`), `record_type`, `subject_id`, `timestamp` (strict
`%Y-%m-%dT%H:%M:%SZ`), `reviewer`, `decision`, `reason` (required ≥10
chars when `decision=reject`; ASCII controls stripped), `evidence`
(`source_uqn_pdf_sha256` + `base_git_commit` + `sig_version`),
`artifact_sha256` (canonical hash of what was signed/verified),
`payload` (record-type-specific).

Sharding: single file v1. Re-evaluate at >10k entries (~5 years).

### decision_provision_bindings (NEW in v2 — the main moat)

Bind each GSTC decision to the provisions it adjudicates AND to the
redactions in force during the disputed tax period. Fields:

- `binding_id`, `decision_id` — opaque.
- `target_act` — enum including `sa-vat-ir` etc. Pre-1b VAT decisions
  with `target_act: sa-vat-ir` and `target_status: pending_1b`.
- `target_provision_ids` — list.
- `disputed_period_start` / `disputed_period_end` — nullable; procedural
  decisions (bank-guarantee admissibility etc.) carry `null` + `case_class: procedural`.
- `applicable_redaction_ids` — **list** (not scalar). Essential for
  period ranges crossing the July 2020 5%→15% boundary.
- `binding_confidence` — `high | med | low`. Low-confidence bindings
  default to `target_status: act_only` (no redaction binding) per
  Master Plan v2 §Moat §NZML-087p sharpened scope.
- `binding_method` — provenance: `regex_v1 | llm_v1 | manual`.
- `validated` + `validated_by` — HITL sign-off tracking.
- `case_class` — `substantive | procedural`.

## Instrument registry

`instruments.json` holds the three instruments behind the VAT Law text
(M/113, M/52, A/638). `_excluded` records what was checked and left out.
Each entry has `sources` (what each source supports and how it was accessed)
and `verification`. While `status` is `needs_uqn_confirmation`, do not sign (except as listed in `_signing_exceptions`)
redactions that depend on its `open_points`. Files under `fixtures/` are
illustrative (paraphrased bodies, invented IDs), so never copy from them.

## Act resolution for decisions

**Hard rule**: resolve `target_act` from decision-number **prefix**
(plus audited per-decision overrides), NOT from body text.
Every VAT decision jurisdictionally recites "نظام ضريبة الدخل" (Income
Tax Law) in its preamble — body-regex matching misroutes **all** VAT
decisions to CIT.

**Enforcement status**: active since NZML-087a. `validate_binding`
checks `target_act` against `data/pit/act_prefix_map.json`:
- `V-`, `VT-`, `VD-`, `VJ-`, `VR-`, `VSR-`, `VTR-` → VAT. The tax group is
  compared, so `sa-vat-law`, `sa-vat-ir` and `gcc-vat-agreement` all pass;
  another tax is an error.
- `VA-` names the appellate forum (VAT + excise, and RETT in practice), not
  the tax. It is unresolved: warning only. For such decisions read the docket
  number in the header (`V`/`VT`/`RVT` VAT, `RET` RETT, `ST` excise).
- `decision_overrides` lists the 28 corpus decisions that are not VAT despite
  their ID (12 RETT, 16 excise). Overrides win over the prefix.
- Unknown prefix → warning; audit it and extend the map.
- **Limit**: chamber prefixes (`VD-`, `VJ-`, `VR-`, `VSR-`, `VTR-`) were audited
  on 2020-2021 decisions only. In 2025-2026 headers the same chambers also
  issue RETT decisions, so audit newer ones and add overrides first.

## Hijri↔Gregorian

Linear ±2-day converter in `build.py:2395-2435` (pre-refactor) is
**replaced** by lookup against `data/calendar/uqn_hijri_gregorian.json`,
which carries the official Umm Al-Qura calendar table. Table populated
in NZML-083 G1 step (lookup rows on first use; store in repo for
reproducibility).

Pre-population: the `ummalqura` / `hijri-converter` Python packages
on PyPI ship vetted tables; evaluate source-code provenance per
global CLAUDE.md supply-chain rules before adding to `.venv`.

## CF Pages file-count projection

Current (2026-12-24 baseline): **9,037 files** (`data/last_release_file_count.json`).
CF Pages free tier hard limit: **20,000**. Warn threshold in
`src/validate/build_sanity.py`: **14,000**. Fail threshold: **18,000**.

| Layer | Files | Cumulative | % of warn |
|---|---:|---:|---:|
| Baseline (2026-12-24) | 9,037 | 9,037 | 64.6% |
| NZML-089 PIT article HTML (Pathfinder 1a VAT: 53 articles × 2 langs) | +106 | 9,143 | 65.3% |
| NZML-089 PIT provision twins (53 × 2 formats: `.json` + `.md`) | +106 | 9,249 | 66.1% |
| Full-corpus VAT (Law M/113 + IR + BR): ~82 IR arts × 2 × 2 + ... | +328 | 9,577 | 68.4% |
| Full-corpus Excise+CIT+RETT+Zakat+E-invoicing (~400 arts × 2 × 2) | +1,600 | 11,177 | 79.8% |
| Full 543 GSTC binding pages (as-live): 543 × 2 (JSON+MD twins) | +1,086 | 12,263 | 87.6% |
| Non-tax PIT (v3 scope): Labor 243 × 2 × 2 = 972 | +972 | 13,235 | 94.5% |

**Decision rule**: Pathfinder 1a + rest of tax stack stays under the
14,000 warn threshold. Non-tax PIT expansion (v3) requires the
twin-migration decision: move `.json`/`.md` provision twins to
Cloudflare R2 via a Worker edge proxy (preserves same-origin
`<link rel="alternate">` requirement from AI-cite layer per NZML-089)
so HTML stays on Pages and twins don't consume Pages file budget.

## Append-only invariants

**Enforced by validator (`src/validate/pit_schema.py`)**:
1. **Monotonic `effective_from`** per `provision_id` — strictly
   increasing, no reorderings.
2. **No unintended overlap or gap** between adjacent redactions
   (`effective_to_gregorian` of row N must equal
   `effective_from_gregorian` of row N+1 − 1 day).
3. **kind enum closed** — unknown instrument kinds fail-close.
4. **ID uniqueness** per entity list (NZML-080 round-6 N3).
5. **Signature-field coupling** — `sha256_signed` non-null implies
   `signed_at` + `signed_by` non-null (NZML-080 round-6 N6).

**Enforced OUTSIDE validator** (git / CI / convention):
6. **Signed redactions are immutable** — git commit-hook concern.
   Planned pre-commit hook or CI step must diff `sha256_signed` fields
   between HEAD and the pending commit and reject any change. Until
   that hook ships, immutability is enforced by convention (see
   Master Plan v2 §Validation §G6).
7. **Instrument effects ↔ redaction cross-check** (warn-level) —
   deferred (NZML-080 round-6 gap 5). Will warn when
   `instrument.effects[].act_id == X` but no redaction anchored to the
   instrument on act X. Noise-sensitive until real data populates.
