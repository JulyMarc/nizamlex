# Versioning audit — nizamlex corpus
_2026-12-23. Owner-flagged ключевой функционал; максимально ответственно._

## Summary (one-line verdict per act)

**Live BOE acts with per-article amendment timeline rendered (NZML-050):**
Labor M/51 · PDPL M/19 · Arbitration M/34 + IR · Bankruptcy M/50 + IR ·
Commercial Courts M/93.

**All other acts (VAT, CIT, Excise, RETT, Zakat, E-invoicing, TP, GCC, GSTC
Rules) currently publish consolidated text only — no version history
rendered.** Of these, sa-vat-ir has rich amendment data in a dormant
pipeline (invisible); sa-income-tax-law-boe is fully ready but not wired
into BOE_ACTS yet.

## Full catalog table

Legend: **Amend rendered** = per-article version timeline visible on prod
article pages. **Amend data** = amendment records present in extracted
JSON. **Source** = origin of the body text.

### Group A — BOE acts, amendments rendered

| Act | Code | Arts | Amend data | Amend rendered | Source | Versioning source of truth |
|---|---|---:|---:|:---:|---|---|
| Labor Law | sa-labor-law | 243 | 104 arts / 124 entries | ✓ | BOE popups | BOE viewer `08381293-...` |
| PDPL | sa-pdpl | 43 | 24 arts / 24 entries | ✓ | BOE popups | BOE viewer (no GUID pinned; SDAIA OTD for EN) |
| Arbitration Law M/34 | sa-arbitration-law | 58 | 3 arts / 3 entries | ✓ | BOE popups | BOE viewer `5535039e-...` |
| Arbitration IR | sa-arbitration-ir | 19 | 1 art / 1 entry | ✓ | BOE popups | BOE viewer `12752a60-...` |
| Bankruptcy Law M/50 | sa-bankruptcy-law | 231 | 2 arts / 2 entries | ✓ | BOE popups | BOE viewer `68204119-...` |
| Bankruptcy IR | sa-bankruptcy-ir | 98 | 1 art / 1 entry | ✓ | BOE popups | BOE viewer `a748e485-...` |
| Commercial Courts M/93 | sa-commercial-court-law | 94 | 1 art / 1 entry | ✓ | BOE popups | BOE viewer `38334008-...` |

**Sanity note:** low amendment counts on Arbitration/Bankruptcy/Commercial
Courts are honest — these acts are recent (2012/2018/2020) and have had
few amendments. Labor Law M/51 (2005) has ~20 years of amendment history
→ 124 entries is expected.

### Group B — BOE amendment data present but NOT rendered (easy wins)

| Act | Code | Arts | Amend data | Amend rendered | Why not | Fix |
|---|---|---:|---:|:---:|---|---|
| Income Tax Law M/1 | sa-income-tax-law-boe | 80 | 9 arts / 12 entries | ✗ | Not in BOE_ACTS; 0 body_en | (1) Haiku EN batch ≈ $2 (2) add to BOE_ACTS (3) wire group landing |

### Group C — Rich amendment data in a different shape, NOT rendered (needs adapter)

| Act | Code | Arts | Amend data | Rendered | Current source | Fix |
|---|---|---:|---:|:---:|---|---|
| VAT Implementing Regulation | sa-vat-ir | 82 | 48 arts / 181 entries | ✗ | ZATCA PDF via `inject_vat_ir_amendments.py` (sa-tax-ref origin); shape = `{before_ar, after_ar, text_ar, page_start, page_end, source_note}` | Option 1: adapter fn mapping (before/after) → (decree/effective_date/text_ar) and call `_article_history_html`. Decree + date info is NOT in current records; may need augmenting from ZATCA amendment PDFs. Option 2: fresh BOE re-ingest for sa-vat-ir (needs search + GUID pin) — gets canonical `{decree, date}` shape.  |

### Group D — Phase 1/2A acts with NO amendment data (needs re-ingest or backfill)

ZATCA PDF pipeline exported consolidated text only. BOE likely carries
amendment popups for all of these.

| Act | Code | Arts | Current source | Primary versioning source candidate | Known difficulty |
|---|---|---:|---|---|---|
| VAT Law M/113 | sa-vat-law-m113 | 53 | ZATCA PDF (vision transcribed) | BOE scrape via `نظام ضريبة القيمة المضافة` | Has weak `edition_history` (edition number only, no decrees) |
| Corporate Income Tax Law | sa-cit-law | 69 | ZATCA PDF | sa-income-tax-law-boe above already has this (same act) — **merge, not re-scrape** | Phase 2A `sa-cit-law` vs BOE `sa-income-tax-law-boe` are the SAME legal act — Phase 2A is the ZATCA snapshot, BOE is the amendment-bearing version. Decide which becomes canonical. |
| CIT Implementing Regulation | sa-cit-ir | 75 | ZATCA PDF | BOE search `اللائحة التنفيذية لنظام ضريبة الدخل` | likely available |
| Excise Tax Law | sa-excise-law | 30 | ZATCA PDF | BOE search `نظام الضريبة الانتقائية` | likely available |
| Excise Implementing Regulation | sa-excise-ir | 67 | ZATCA PDF | BOE search | likely available |
| RETT Law | sa-rett-law | 20 | ZATCA PDF | BOE search `نظام ضريبة التصرفات العقارية` | likely available |
| RETT Implementing Regulation | sa-rett-ir | 15 | ZATCA PDF | BOE search | likely available |
| Zakat Decree M/40 | sa-zakat-decree-m40 | 3 | ZATCA PDF | BOE search by RD `م/40` | likely available |
| Zakat Implementing Regulation | sa-zakat-ir | 128 | ZATCA PDF | Ministerial resolution — BOE may or may not have it as separate viewer | medium risk |
| E-Invoicing Regulation | sa-einvoicing-reg | 7 | ZATCA PDF | ZATCA board resolution; BOE unlikely | high risk — may not be on BOE |
| E-Invoicing Resolution | sa-einvoicing-res | 11 | ZATCA PDF | ZATCA | high risk |
| Transfer Pricing Bylaws | sa-tp-bylaws | 27 | ZATCA PDF | ZATCA Governor decision; BOE unlikely | high risk |
| GCC VAT Framework Agreement | gcc-vat-agreement | 79 | ZATCA PDF | **GCC-level multilateral — not amendable by a single state.** Versioning = Gulf Cooperation Council edition. BOE unlikely. | unique — skip, mark "no amendment history by design" |
| GSTC Rules | sa-gstc-rules | 9 | GSTC portal | Directly from gstc.gov.sa (Ministerial decision history) | medium — possible via MOJ laws portal |
| GSTC Committee Rules | sa-gstc-committee-rules | 51 | GSTC portal | gstc.gov.sa or MOJ | medium |

## Three levers for each act

For an act to show per-article version timeline on nizamlex, **three
things must line up**:

1. **Raw body text** — an authoritative AR body per article (we have this
   for all 23 acts today).
2. **Amendment records** — list of `{royal_decree_or_resolution,
   effective_date_hijri, text_ar, source_url, article_affected}`. BOE
   acts provide this via the popup structure. Phase 2A ZATCA PDF pipeline
   doesn't export this.
3. **Render wiring** — the article render function must call
   `_article_history_html(article, act, lang)`. Currently only
   `render_boe_article_page` does; `render_article_page` (VAT Phase 1)
   and `render_phase2a_article_page` do NOT.

**Any act is missing at least one of these three** until all three are
in place.

## Proposed execution plan (per owner approval)

The plan has 5 waves, ordered by cost / risk / payoff:

### Wave 1 — Group B quick win (≈ 1 hour, ≈ $2 Haiku)

**Promote `sa-income-tax-law-boe` to a live act.**
- 80 articles with amendment data already extracted.
- Needs Haiku EN batch (same script as NZML-067).
- Add to BOE_ACTS under group `income-tax` / slug `law`.
- Replaces current Phase 2A sa-cit-law (same act) — Phase 2A becomes a
  fallback snapshot or is retired.

### Wave 2 — Group C VAT IR adapter (≈ 1-2 hours, no cost)

**Render the already-extracted VAT IR 181 amendment entries.**
Two sub-options:
- (A) **Build adapter** mapping `{before_ar, after_ar}` → the
  `_article_history_html` shape. Low-risk because data exists; decree
  + date would be `"unknown / ZATCA inline"` — honest.
- (B) **BOE re-ingest sa-vat-ir** to get canonical
  `{decree, date, viewer_pdf_url}` shape. Higher-fidelity but 30-min
  scrape + parse.

Recommendation: (A) first (ships visible version history fast with the
data we already have), (B) as NZML-068b follow-up to upgrade shape.

### Wave 3 — Group D tax-stack BOE re-ingest (≈ 2-3 hours, ≈ $8-12 Haiku)

**Re-ingest via Jeddah VM, in order of likely BOE availability:**

Order by risk ascending (easier first, as proof of pattern):
1. VAT Law M/113 (`نظام ضريبة القيمة المضافة`) — high confidence it's on BOE
2. VAT IR (`اللائحة التنفيذية لضريبة القيمة المضافة`) — BOE scrape of
   same act handled in Wave 2 or here
3. Excise Law + IR
4. RETT Law + IR
5. Zakat M/40 Decree (search `م/40`) — small act
6. Zakat IR — medium risk (Ministerial resolution; may be absent)
7. CIT IR (CIT Law is Wave 1) — medium risk

### Wave 4 — Group D ZATCA-only acts (NO BOE path)

**E-Invoicing + TP Bylaws + GSTC Rules + GSTC Committee Rules.**

These are ZATCA Governor/Minister decisions or GSTC regulations. BOE's
scope is Royal Decrees + Umm Al-Qura publications; these likely aren't
indexed in BOE. Owner decision needed:

- (A) Accept "no amendment timeline" with a clear per-act disclaimer.
  Render consolidated text + a static note "Amendment history not
  tracked in this version — consult ZATCA / GSTC source".
- (B) Build a manual amendment registry by cross-referencing ZATCA's
  governor-decision index and GSTC's resolution list. Labor-intensive;
  produces authoritative data if done.
- (C) Hybrid — track MAJOR amendments (press release / decision ID) in
  a lightweight `data/amendments/<act>.yaml` file, render through same
  `_article_history_html` adapter.

### Wave 5 — GCC VAT Framework Agreement (special case)

The 2017 GCC VAT Agreement is a multilateral treaty between six Gulf
states. Amendments require a GCC Council decision, not a single state.
**By-design: no per-article amendment timeline.** Add an explicit "GCC
multilateral — see GCC Secretariat for version history" banner on the
act landing.

## Cross-check needed

- **Phase 2A `sa-cit-law` vs BOE `sa-income-tax-law-boe`**: are these
  BOTH the Income Tax Law M/1? If yes — which is canonical? The BOE
  version has amendment data; the Phase 2A version has the ZATCA
  consolidated text. Likely the correct call is: promote BOE as
  canonical (sa-income-tax-law-boe); retire sa-cit-law; migrate any
  decision cross-refs.
- **VAT Law M/113's `edition_history`**: the schema is `{n, effective_from,
  ...}`. Where does this come from? Probably sa-tax-ref ZATCA "edition"
  metadata (ZATCA republishes the law with new edition numbers when
  amendments land). This is a WEAKER signal than BOE popups but is
  consistent — can we augment it with BOE amendment data via re-ingest?
  Likely yes.

## Verification protocol per act (per owner's "responsible + re-checked" ask)

For every act we promote to a version-timeline-rendering state:

1. **Primary source verification** — BOE viewer GUID matches the AR
   title + royal-decree number. Checked via ingest_sanity gate.
2. **Amendment count sanity** — our extracted count vs BOE popup count
   (visible in BOE's `مادة معدلة` filter). Spot-check first 3 articles.
3. **Cross-validation with secondary source** — WIPO Lex, MOJ laws
   portal, or Umm Al-Qura primary. If BOE and secondary disagree on
   amendment count by > 10%, pause + investigate.
4. **Golden test** — one known-amended article from each act becomes
   a unit test fixture; its amendment timeline must render.

## What's needed from the owner now

1. **Wave 1 go/no-go** — promote `sa-income-tax-law-boe`?
2. **Wave 2 strategy** — VAT IR adapter (A) vs BOE re-ingest (B)?
3. **Wave 3 scope** — all 7 tax-stack acts, or just priority ones?
4. **Wave 4 policy** — accept "no timeline" disclaimer, or invest in
   manual amendment registry?

**Before executing any wave**, this plan goes through Fable + Neon
triangulation (consequential-plan gate, per project protocol). Each
wave's per-act procedure gets the ingest sanity gate; each release gets
the build sanity gate. Golden tests get added per act. No silent
promotion.
