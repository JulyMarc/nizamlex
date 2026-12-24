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
│   └── decision_provision_bindings.schema.json
├── fixtures/             — minimal valid examples for each entity
│   ├── instruments.example.json
│   ├── provisions.example.json
│   ├── amendment_events.example.json
│   ├── redactions.example.json
│   ├── act_successions.example.json
│   ├── circular_bindings.example.json
│   └── decision_provision_bindings.example.json
├── instruments.json      — GLOBAL registry (cross-act), populated by NZML-083 G1
├── <act_id>/             — per-act derived views
│   └── redactions/       — one JSON per redaction_id
│       └── <provision_id>@<effective_from>.json
└── decision_provision_bindings.json — main moat, NZML-087p pilot subset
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

### amendment_events (immutable ledger)

One row per `(instrument_id, provision_id, operation)`. Immutable:
once recorded, never rewritten. Fields: `event_id`, `instrument_id`,
`provision_id`, `operation` (replace | insert | delete | renumber),
`amended_scope` (whole | para:a | def:worker | ...),
`quoted_amendment_text_ar` (verbatim Umm Al-Qura quote).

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

## Act resolution for decisions

**Hard rule**: resolve `target_act` from decision-number **prefix**
(V/VT/VA/VD committee + decision-number pattern), NOT from body text.
Every VAT decision jurisdictionally recites "نظام ضريبة الدخل" (Income
Tax Law) in its preamble — body-regex matching misroutes **all** VAT
decisions to CIT. Fail-closed in validator.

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

## Append-only invariants (enforced by validator)

1. **Monotonic `effective_from`** per `provision_id` — no reorderings.
2. **No unintended overlap** between adjacent redactions.
3. **Signed redactions are immutable** — if `sha256_signed` is present
   in HEAD and changes in a commit, validator fails CI.
4. **Instrument effects don't contradict act redactions** — if
   `instrument.effects[].act_id == X` and `act X` has no redaction
   anchored to this instrument, validator warns.
5. **kind enum** closed — unknown kinds fail-close (catches schema drift).
