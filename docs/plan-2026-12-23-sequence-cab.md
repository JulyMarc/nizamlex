# Execution sequence (c → a → b-059) — 2026-12-23

Owner approved 2026-12-23 after /checkpoint. Order chosen on risk-reduction then
reputation-investment logic:

1. **(c) NZML-053** close the only open Fable-level compliance gate — cheapest,
   removes residual legal risk around the GSTC-decisions republication.
2. **(a) NZML-063** restore the three real Laws that were unpublished
   2026-12-23 (M/34 Arbitration Law / M/50 Bankruptcy Law / M/93 Commercial
   Courts Law) via Jeddah VM, pinned viewer GUIDs, ingest-gate validated.
3. **(b) NZML-059** ship the static agent-citation layer (schema.org
   Legislation JSON-LD complete, HTML provenance block, `.json`/`.md` twins,
   updated `/llms.txt`) — biggest investment in the AI-cite KPI.

Each step's design below is the starting draft for Fable + Neon triangulation
(reports under `~/reports/nizamlex-plan-cab-2026-12-23/`). Execute step only
after its design receives review and any converged corrections.

---

## (c) NZML-053 — M/41 citation gate close

### Goal
`docs/decision-policy-m41.md` currently claims the GSTC-decisions full-text
republication is allowed under KSA Copyright Law M/41, but does NOT cite the
exact article or carry the primary-source URL. Fable left this as an open
gate during NZML-037.

### Deliverable
Appended citation footnote with:
- M/41 article number (likely Art 7 — "official texts of a legislative,
  administrative or judicial nature" exclusion — to be verified).
- Exact Arabic text of that article (copy-paste from boe.gov.sa with
  pinned viewer GUID).
- Unofficial EN translation marked as such.
- Primary source URL (boe.gov.sa viewer, snapshot date).
- SHA256 of downloaded PDF (if PDF-only).

### Steps
1. Search boe.gov.sa via Jeddah VM for royal decree "م/41" by number
   (NOT by topic name — same precaution as NZML-063).
2. Confirm it is the Copyright Law (1424 H / 2003 G) by preamble check.
3. Capture viewer GUID; add registry entry under `in_force` with a one-off
   extracted JSON? — **Design question for Fable+Neon:** should M/41 go
   into the publication corpus (its own `/sa/ip/law/`) or stay citation-
   only? Reader value and SEO fit differ from tax-law core.
4. Extract Art 7 (or whichever carries the exclusion) + preamble + closing.
5. Update `docs/decision-policy-m41.md` with the complete citation block.
6. Cross-check two external oracles (WIPO Lex SA, academic citation).
7. Add changelog line + close Fable gate.

### Open design questions for Fable+Neon
- Is Art 7 of M/41 (2003) actually the operative clause, or has the
  2014/2020 amendment superseded it with a different article number?
- Does the "official texts" exemption apply to GSTC decisions, which are
  compiled and formatted by MOJ? MOJ may claim editorial copyright on the
  compilation even if individual decisions are exempt.
- Should we keep the "verbatim text" feature live during verification, or
  revert to summary-mode until citation lands?

---

## (a) NZML-063 — re-scrape real M/34, M/50 Law, M/93 Law

### Goal
Return structurally-correct Laws under `/sa/arbitration/law/`,
`/sa/bankruptcy/law/`, `/sa/commercial-court/law/`. Registry entries already
exist under `planned` in `data/acts_registry.yaml`.

### Steps per act (sequential, one act per session; Fable+Neon rec)
1. SSH Jeddah VM, boe.gov.sa search by RD number (`م/34`, `م/50`, `م/93`).
2. Inspect the first hit's preamble in the viewer: must say "نظام" (Law),
   NOT "اللائحة التنفيذية" (Regulation). Must NOT contain "نائبنا العام"
   (pre-1953 archaic marker).
3. Confirm article count visually matches planned registry (58 / 231 / 69
   within ±tolerance).
4. Capture viewer GUID from URL into registry entry (promote `planned` →
   `in_force`, fill `extracted_file` and `boe_viewer_guid`).
5. Run `src/parse/parse_boe_popups.py` with pinned URL → produce new
   `boe-<slug>.json` under `data/extracted/`.
6. Run `.venv/bin/python3 src/validate/ingest_sanity.py` — gate MUST PASS
   before next step.
7. Add act_id to `BOE_ACTS` in `src/render/build.py`.
8. `python3 scripts/release.py --dry-run --no-tg` — confirm +N article
   pages built, no smoke regressions.
9. Full release.
10. Smoke-check new act landing page + 2 random article pages (desktop +
    mobile, EN + AR) via `scripts/smoke.py`.

### Open design questions for Fable+Neon
- Also publish Arbitration IR (`/sa/arbitration/ir/`) and Bankruptcy IR
  (`/sa/bankruptcy/ir/`) from quarantined extracted JSONs, now that the
  real Laws will be live and the IR→Law parent link can be rendered?
  Benefit: completeness, honest "see the implementing regulation" link.
  Risk: compounds the surface area of mislabel-era URLs.
- 1931 Ottoman Commercial Code — leave quarantined, open a separate
  `historical-codes` status model later (NZML-064 idea), or publish now
  with heavy "largely repealed" banner?
- Order of three acts: Arbitration first (simplest, 58 arts) → Bankruptcy
  (biggest, 231 arts) → Commercial Court (most amendments)?

---

## (b) NZML-059 — static agent-citation layer

### Goal
Make nizamlex articles cite-able by AI agents (Claude, ChatGPT,
Perplexity) as a primary source. The Fable+Neon ideas-review
(2026-12-22) ranked static-only ABOVE MCP and above `?format=json`.

### Static-only slice (no MCP, no dynamic endpoints)
Four pieces, each independently shippable:

**1. schema.org/Legislation JSON-LD per article page** (audit + complete)
```jsonld
{
  "@context": "https://schema.org",
  "@type": "Legislation",
  "name": "<EN article title>",
  "legislationIdentifier": "KSA M/51, Art <N>",
  "legislationDate": "<decree_date_hijri converted to Gregorian>",
  "legislationType": "Act" | "Regulation",
  "legislationJurisdiction": "SA",
  "isPartOf": { "@type": "Legislation", "name": "<act EN name>",
                "url": "<act permalink>" },
  "inLanguage": ["ar", "en"],
  "datePublished": "<snapshot_date>",
  "license": "https://nizamlex.com/about/#license"
}
```
Current build emits partial JSON-LD; audit against this schema + confirm
every article/decision page carries it.

**2. HTML provenance block on article pages** (visible, collapsible)
```html
<details class="provenance" open>
  <summary>Source &amp; provenance</summary>
  <dl>
    <dt>Act</dt><dd>Labor Law — نظام العمل (M/51, 1426/08/23 H)</dd>
    <dt>Article</dt><dd>77</dd>
    <dt>Snapshot</dt><dd>2026-12-22</dd>
    <dt>Primary source</dt>
    <dd><a href="boe viewer URL">Bureau of Experts official viewer</a></dd>
    <dt>AR body SHA-256</dt><dd><code>&lt;hash&gt;</code></dd>
    <dt>English</dt>
    <dd>Unofficial translation (Haiku 4.5 batch 2026-12-22).
        Arabic original is authoritative.</dd>
    <dt>License</dt>
    <dd>Official texts not subject to copyright per KSA M/41 Art 7
        (see <a href="/about/#license">license</a>).</dd>
  </dl>
</details>
```

**3. Static JSON + Markdown twins** per article
- `<article-permalink>/data.json` — canonical structured record (number,
  title_ar, title_en, body_ar, body_en, body_en_source, amendments[],
  provenance). CF `_headers` serves it with
  `Content-Type: application/json; charset=utf-8`.
- `<article-permalink>/data.md` — plain markdown: article headline,
  AR body, EN body, provenance footer. Content-Type `text/markdown`.
- Scale estimate: 3491 HTML × 2 twins ≈ 7000 extra files. CF Pages limit
  is 20 000 per deploy (ample). Deploy time likely +15-30s.

**4. `/llms.txt` update** with AI-cite guidance
- Current `/llms.txt` already lists provenance pattern. Append:
  canonical article URL template, twin-file paths, JSON-LD identifier
  field, authoritative-AR-vs-unofficial-EN warning, per-article SHA-256
  availability, license notice.

### Open design questions for Fable+Neon
- `.json`/`.md` as nested paths (`.../article-77/data.json`) vs
  siblings (`.../article-77.json`). CF Pages Direct Upload handles both;
  nested is cleaner for discovery, siblings is friendlier to curl without
  trailing-slash gymnastics.
- Should JSON-LD duplicate provenance, or only carry identifier + source
  URL while HTML `<details>` block carries human-readable chain?
- Does the visible `<details>` provenance clutter the reading experience?
  Default open vs closed. Fable's "foreign counsel" reader persona may
  want it open; Neon's "scan for one article" persona may want it closed.
- SHA-256 of what? Options: raw AR body string / whole extracted JSON /
  entire built HTML. "AR body" is most useful for agents verifying
  quotation; others are build-time artefacts.
- Does `/llms.txt` need per-section hashes so agents detect stale cache?
- Risk of making the site "too ergonomic for scraping" — any brand/
  competitive reasons to NOT make bulk download easy?

### KPI link
Direct contribution to AI-cite ≥1/quarter baseline (currently 0/6).
Secondary: foreign-counsel SEO via rich snippets.

---

## Review protocol

1. This doc is the single input to Fable + Neon.
2. Both receive identical prompts (saved under
   `~/reports/nizamlex-plan-cab-2026-12-23/`).
3. On divergence, parent (Claude) picks or asks owner.
4. Converged corrections written back to this doc as "Review outcome"
   section before (c) execution begins.
5. Each step's own execution may surface new design questions — those
   run through Fable+Neon similarly before committing.

## Review outcome

(empty until Fable+Neon ran)
