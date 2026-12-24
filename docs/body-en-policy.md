# body_en Policy (NZML-082)

_Authored 2026-12-24 as a Phase 1 Foundation deliverable of the PIT Pivot v2
plan. Codifies how `redactions.body_en` is populated across historical
redactions. Enforced by `pit_viewer.py` renderer and Fable QA step._

## Rule (Option C)

`body_en` carries full verified English translation ONLY on:

1. **Latest redaction** of every provision (the SEO surface).
2. **Landmark redactions** — instrument-flagged `is_landmark_en: true`.

All other historical redactions store:

- `body_ar` — verified Arabic authentic text (always required).
- `en_delta_summary` — 1-2 English paragraphs describing what the
  amendment substantively changed (what was added, what was removed,
  what was replaced; no interpretation, no advice).

The viewer renders the AR body prominently, with the EN delta summary
below under an explicit banner (see UI rule 3).

## Why Option C (and not full historical EN)

- **49% MAJOR translation rate on NZML-039** on current VAT decision
  text with a convergence oracle available. Historical redactions have
  no EN oracle at all (OTD translates only current law; Big-4 alerts
  are point-in-time, not retrospective). Full historical EN would
  increase both likelihood and undetectability of errors.
- **Editorial-negligence exposure** per Neon round-4 §Q8: publishing
  "the English text of the law in force on date X" is a concrete,
  reliance-inducing claim. Covered by the EUR-Lex-style disclaimer
  only if we restrict EN to verified material.
- **Owner-review cost**: full EN per historical redaction = 2-3× review
  hours per act. Owner-hours is the dominant bottleneck (Fable
  round-5 §Q3.4). Cutting review surface at the EN layer matters.
- **SEO surface demand**: Google Ads data shows all non-KSA EN search
  volume is **current-law-centric** (`saudi labor law`, `saudi income
  tax`). Nobody searches for "saudi vat article 2 as of 2019" at
  volume. Historical EN would not win incremental traffic.
- **The 543 GSTC decisions already have EN summaries**. The
  decision→historical-redaction binding is the moat, not the AR→EN
  historical translation.

## Three enforcement provisos

### Proviso 1 — Latest-EN provenance (hard rule)

Full EN on the latest redaction MUST come from an existing verified
source, never from LLM-generated English alone:

- **sa-tax-ref enriched** (VAT Law M/113, Phase 2A acts): the enriched
  JSON already carries verified `body_en` reviewed against the ZATCA
  consolidation.
- **Bureau of Experts OTD** / **ministry mirrors** (SDAIA for PDPL,
  MISA for Bankruptcy, HRSD for Labor) — where the translation exists.
- **Haiku 4.5 MT** (e.g. NZML-043c, NZML-067) — permitted ONLY with
  Fable QA pass + explicit `body_en_source: haiku_mt_qa_<date>`
  provenance tag. Visible "Unofficial machine translation" banner on
  the rendered page.

Haiku 4.5 is permitted to generate `en_delta_summary` directly (it's
a summary, not canonical translation; failure mode is bounded).
Haiku is NEVER permitted to generate `body_en` on landmark redactions
without the proviso-1 QA cycle.

### Proviso 2 — `is_landmark_en` is an instrument flag (schema rule)

Whether a given redaction gets full EN is determined by the triggering
instrument, not per-redaction prose argument. The `instruments` entity
carries:

```yaml
is_landmark_en: bool
landmark_reason: str  # e.g. "VAT 5%→15% rate change; cross-border practitioner lookup"
```

Current enumerated landmarks (updated when a new instrument qualifies):

| Instrument | Act | Landmark reason |
|---|---|---|
| A/638 (1441H / 2020) | sa-vat-law | VAT 5%→15% rate change (July 2020) |
| M/70 (1439H / 2017) | sa-cit-law | Chapter 10 repeal + fiscal-year applicability boundary |
| (TBD) | sa-excise-law | Excise rate changes if any emerge in G1 register |

When a new amending instrument is registered (G1 step of NZML-083), the
owner decides `is_landmark_en` in the diff-review pass. Default: `false`.

Rationale: a per-redaction "is this important enough for full EN" scope
creep pattern would re-open the question every amendment. Putting the
decision on the instrument enum eliminates that debate.

### Proviso 3 — UI asymmetry banner (renderer rule)

When the PIT viewer shows a historical redaction with `body_en == null`,
it MUST render an explicit banner:

> *"Historical versions: Arabic authentic text + English editorial
> summary of changes. Full English text verified only on the latest
> redaction and landmark instruments."*

AR equivalent:

> *«النسخ التاريخية: النص العربي الأصلي + ملخص تحريري إنجليزي
> للتغييرات. النص الإنجليزي الكامل متاح فقط على النسخة الحالية
> والأدوات الفارقة.»*

An EN reader opening the date-picker and seeing AR + 1-2 EN paragraphs
should understand what they're getting without this reading as a bug.

The banner is not optional and is not user-dismissible. Enforced in
`pit_viewer.py` as a template section (not per-page prose).

## Rejected alternatives

**Full EN on all historical redactions (Option A)**: rejected per
proviso-rationales 1 and 2 above. Blockers: 49% MAJOR rate, no oracle
for historical EN, editorial-negligence exposure, 2-3× owner-review
cost.

**AR-only on historical redactions, no EN at all (Option B)**: rejected.
Even an EN reader following a GSTC-decision→historical-redaction link
needs *some* English context. "What changed between this and the next"
is bounded enough for Haiku + Fable QA.

**Mixed (Option D — Haiku full EN + aggressive QA flag)**: rejected as
NZML-039 showed MAJOR rates were not budget-bounded within sane
re-translate loops.

## Enforcement locations

- **Schema**: `redactions` entity in `data/pit/`
  (`body_ar` required; `body_en` nullable; `en_delta_summary` required
  when `body_en` is null).
- **Instrument tagging**: `instruments.is_landmark_en` set during
  NZML-083 G1 register + G6 review signoff.
- **Renderer**: `pit_viewer.py` dispatches:
  - `body_en` present → render full bilingual layout (AR left, EN right).
  - `body_en` null → render AR body + `en_delta_summary` + Proviso-3
    banner above.
- **Build gate**: `src/validate/build_sanity.py` extended to assert
  every published redaction either has `body_en` OR `en_delta_summary`
  (not both empty).
- **Twin writers**: `.json` and `.md` twins include `body_en` only
  when present (per-provision bilingual twins only for latest + landmark
  redactions; historical twins include AR + delta-summary only).

## Related

- Supersedes implicit v1 policy "`body_en` field exists in redactions"
  without enforcement rule.
- Addresses Fable round-5 §Q4 (body_en Option C defensibility) + 3
  provisos.
- Interacts with NZML-039 MT lessons, NZML-043c / NZML-067 Haiku
  batch patterns, and AI-cite static layer NZML-089 (static HTML
  changelog respects same AR + EN-summary layout for crawlers).
