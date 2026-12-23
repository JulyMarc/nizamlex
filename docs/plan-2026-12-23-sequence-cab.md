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

## Review outcome (2026-12-23, Fable + Neon converged)

Reports: `~/reports/nizamlex-plan-cab-2026-12-23/{fable,neon}.md`.

### Critical factual correction (external WebSearch verified)

Our policy doc `docs/decision-policy-m41.md` is anchored on a **repealed law**.

- **M/41 (1424H / 2003)** — the Copyright Protection Law we cite — **has been
  repealed**. Within M/41 itself the "official texts" exclusion was Article 4(1),
  not Article 7 (Art 7 governed folklore).
- The replacement is **Royal Decree M/169** (14/08/1447H = 2 Feb 2026, published
  in Umm Al-Qura 13 Feb 2026, entered into force 12 Aug 2026, 180 days post-
  publication; CoM Decision 560 of 08/08/1447H).
- Under M/169, the exclusion sits in **Article 4(2)** and now explicitly covers
  *"decisions and orders issued by administrative and quasi-judicial
  committees"* — this strengthens the basis for republishing GSTC decisions.
- Primary sources (verify verbatim before shipping):
  - https://www.uqn.gov.sa/decisions-and-regulations/4000303 (royal decree)
  - https://www.uqn.gov.sa/decisions-and-regulations/4001498 (implementing
    regulations)
- Secondary (triangulation): Trowers, Baker McKenzie, Mondaq, AO Shearman.

### Convergence on step (c) M/41 → M/169

- Rename `docs/decision-policy-m41.md` → `docs/decision-policy-m169.md`; keep
  a short stub at the old filename pointing forward so any earlier external
  reference still resolves.
- Cite M/41 Art 4(1) only as repealed predecessor; governing clause is
  **M/169 Art 4(2)**.
- Verify the exact Arabic text + numbering on the Jeddah VM against both
  boe.gov.sa and uqn.gov.sa before committing the final citation.
- Add a note: the exemption covers the underlying decision text only, not
  editorial headnotes/commentary that GSTC/MOJ may add in their compendium
  — our rendering already ships the body only, no imported headnotes.
- **Divergence resolved (citation-only, not full-act publication):** M/169
  stays citation-only in the policy doc. Fable argued for publishing as
  `/sa/ip/law/`; Neon argued citation-only. Citation-only is the smaller
  reversible first step — if later we want the full act, nothing in this
  decision blocks that.
- GSTC full-text decisions **stay live** during the 14-day verification
  window (both reviewers agreed). Reverting 543 URLs for a 2-day fix
  causes unnecessary GSC churn.
- **New single-source-of-truth for the citation** (Fable's key correction):
  add a `references:` section to `data/acts_registry.yaml` containing one
  entry for the copyright-exception clause (law RD, Hijri + Gregorian
  dates, article number, exact AR text, unofficial EN, source URL, retrieved
  timestamp, SHA-256 of AR text). Both the policy doc AND the b-059
  JSON-LD/HTML provenance templates read from this one file — a change to
  the citation changes one file, not thousands of pages.

### Convergence on step (a) re-scrape

- **New order (swap from draft):** **M/34 Arbitration (58 arts) → M/93
  Commercial Courts (69) → M/50 Bankruptcy Law (231)**. Stress-test the
  gate on the two small acts before the large one.
- Identity check: **royal-decree number PLUS Hijri decree date PLUS exact
  Arabic title** — not just the "نظام" vs "اللائحة" word check. RD numbers
  collide across Hijri years (Neon). Extend `acts_registry.yaml` planned
  entries with `decree_date_hijri` (already present on `in_force` entries;
  propagate to `planned`).
- Add an `amended_through` field to each registry entry so BOE viewer's
  consolidated-vs-original-text choice is explicit.
- Known-article substantive check: compare Art 1 + one signature
  substantive article against an external law-firm summary before
  promoting to in_force. Not just structural pass of the gate.
- **IRs defer to NZML-063b** (follow-on): after the three Laws land,
  re-scrape Arbitration IR and Bankruptcy IR fresh (NOT from the quarantined
  JSONs), gate-validate them as IRs, publish under `/sa/{slug}/ir/` with
  bidirectional link to the parent Law.
- 1931 Commercial Code stays quarantined. Reopen only if we build an
  explicit `legislationLegalForce: NotInForce` status model with `noindex`.
- Post-restore: run `scripts/smoke.py` on each act's landing + 2 random
  articles (EN + AR, desktop + mobile); CF cache purge; GSC URL Inspection
  on the 3 hubs; `<lastmod>` refresh in sitemap.

### Convergence on step (b-059) static layer

JSON-LD corrections (merge both reviewers):

- `legislationIdentifier` include Hijri year (`"SA:RD:M/51-1426H:Art-77"`)
  to prevent RD-number collisions.
- `legislationJurisdiction`: `{"@type":"Country","name":"Saudi Arabia","identifier":"SA"}`.
- `datePublished` = statute's official publication date (NOT our snapshot);
  `dateModified` = our snapshot_date.
- Add `legislationLegalForce: https://schema.org/InForce` (or `NotInForce`)
  — critical for agents filtering live vs repealed law.
- Add `isBasedOn` (or `sameAs`): pinned boe.gov.sa viewer URL — binds our
  page directly to the sovereign source (Fable: "важнейшее поле для AI-cite").
- `sdPublisher` = nizamlex; do NOT set `publisher` (we are not the statute
  author).
- Add `@id` = canonical article URL.
- For AR-authoritative/EN-unofficial, express the EN text as `workTranslation`
  and keep `inLanguage: "ar"` on the top-level `Legislation` node, plus an
  explicit `usageInfo` note.
- GSTC decision pages: emit `@type: "DigitalDocument"` (not `"Legislation"`)
  with `citation` linking the statutes cited.

HTML provenance block:

- **Closed by default** (omit `open` attribute), with a single-line
  informative `<summary>` carrying the most important provenance signals.
  Full `<dl>` only shows on expand.

`.json`/`.md` twins:

- **Sibling paths** (`.../article-77.json`, `.../article-77.md`) — the AI-
  agent and curl convention.
- Add `<link rel="alternate" type="application/json" href="…">` and the same
  for `text/markdown` in every article page's `<head>`.
- CF `_headers` serves `.json` as `application/json; charset=utf-8` and
  `.md` as `text/markdown; charset=utf-8`.

SHA-256:

- Scope: canonicalised AR body only — `sha256(utf8(nfc(strip(body_ar))))`.
- Recipe documented in `/llms.txt` (so agents can independently verify).

`/llms.txt` additions:

- **Per-act Markdown index files** (`/sa/labor/law.md` listing all article
  numbers, titles, `.md` URLs) referenced from `/llms.txt` — gives agents
  a clean 2-hop lookup.
- **Copy-pasteable canonical citation template** (both reviewers flagged
  this; LLMs reliably echo explicit citation formats).
- **Coverage table** with snapshot dates and explicit non-coverage.
- Hash-spec documentation for the AR body SHA-256.

### Blind spots to absorb (new scope added to the sequence)

1. **AI crawler reachability audit** (prerequisite for b-059 to move the
   KPI): verify `robots.txt` and CF Bot Fight Mode explicitly allow
   `OAI-SearchBot`, `ChatGPT-User`, `Claude-SearchBot`, `Claude-User`,
   `PerplexityBot`, `Googlebot`. Done during step (b-059).
2. **IndexNow wired into `release.py`** — direct discovery feed for Bing
   (which backs ChatGPT Search and Perplexity). Done during step (b-059).
3. **AI-cite measurement protocol**: a fixed probe-prompt suite run across
   ChatGPT/Perplexity/Claude monthly, plus CF bot-traffic log analysis on
   `.json`/`.md` fetches. Without this, b-059 is unfalsifiable. Shipped as
   part of (b-059) deliverable.
4. **Machine-readable corrections feed** (`/changelog.json` + visible
   `/changelog/`) — direct lesson from the 2026-12-23 incident. Each
   surgical-C/restore becomes a public dated entry. Done during (a) for
   the three re-scraped acts, extended during (b-059) to a feed.
5. **CF Pages 20 000-file deploy ceiling check**: current 3 491 HTML +
   ~360 restored articles + future scope ≈ 12 000+ files once twins land.
   Add a count check to `scripts/release.py` (warn ≥15 000, fail ≥18 500).
   Done at the start of (b-059).
6. **Single-source-of-truth for the copyright citation** (Fable) —
   implemented as a `references:` section in `data/acts_registry.yaml`
   consumed by policy doc and JSON-LD/HTML templates (see step (c) above).

### Execution gate

Updated plan reviewed; begin step (c) with these amendments. No further
Fable+Neon pre-execution review required unless a material new design
question surfaces mid-step.

---

## NZML-065 scope + Fable+Neon validation outcome (2026-12-23 late)

After (c), (a), and b.1..b.3 shipped, the remainder of NZML-059 lives
in **NZML-065**: b.3 tail + b.4 twins + b.5 discovery + guardrails +
KPI. Fable+Neon reviewed the plan (reports under
`~/reports/nizamlex-nzml065-validation-2026-12-23/`). Converged
corrections:

### Pre-flight proven (not just planned)
- **CF Pages Direct Upload auto-Content-Type works for `.json` and `.md`**.
  Manual probe deploy 2026-12-23: `.json` → `application/json`, `.md` →
  `text/markdown; charset=utf-8`. No `_headers` glob needed. Fable's
  #1 concern cleared before implementation.
- **CF Pages Direct Upload ignores dotfiles** (SPA fallback-served the
  root `index.html` for `.content-type-probe.json`). Keep twin paths
  non-hidden.

### New execution order (converged)
1. **b.5a first** — CF ceiling guard in `release.py`: **14 000 warn /
   18 000 fail**, plus single-build delta guard (warn on +3 500 files).
   Ship BEFORE b.4 doubles the file count.
2. **b.3 tail** — build a shared Python helper that pulls
   `boe_viewer_guid` from `data/acts_registry.yaml.in_force.<act_id>`
   at build time. Use it in every top-level `Legislation` JSON-LD
   block for `isBasedOn` (BOE viewer URL, since it's the actual
   derivation source) and `@id`. Warn-but-emit when GUID is empty
   (currently 5/27 acts have GUIDs; Fable flagged this gap).
3. **b.4** — twins + ABSOLUTE `<link rel="alternate">` URLs +
   `<details>` block + `/llms.txt` rewrite.
4. **Post-build validator** — fail-closed check in release.py (after
   build, before deploy): every `<link rel="alternate">` target
   exists in `site/`, every `.json` twin parses, every JSON-LD block
   parses, every `boe_viewer_guid` link is a valid `https://` URL.
   This is the Fable+Neon #6-#blind-spot crosscut that prevents a
   repeat of the 2026-12-23 silent-publish class of bug.
5. **b.5b** — IndexNow diff-based (hash-based change detection; never
   on cosmetic deploys), ONE deliberate bulk submission after
   NZML-065 goes live. KPI probe suite.

### Critical factual fixes to the plan text
- **`datePublished` was mis-mapped**. `decree_date_hijri` is the royal-
  decree **issuance/signature** date — this maps to
  **`legislationDate`**. Umm Al-Qura **gazette publication date** is a
  separate field we don't always have in the manifest; map that to
  `datePublished` only when present. Do NOT approximate. `dateModified`
  stays = `snapshot_date`.
- **`<link rel="alternate">` MUST be absolute URLs**. Relative
  `href="article-N.json"` inside `article-N/index.html` resolves to
  `/article-N/article-N.json` and 404s on every page (Neon's #6).
- **Decisions get their own `.json` schema**, NOT the law schema with
  blank `royal_decree`/`article_number`. Decision pages' JSON-LD type
  flips to `DigitalDocument` with `citation` array linking the
  statutes applied.
- **`isBasedOn` = BOE viewer URL** (Fable+Neon concur): BOE serves the
  consolidated post-amendment text that matches our hash; Umm Al-Qura
  publishes original + separate amendments. Mislabelling the source
  there would break SHA-256 traceability.
- **Hash recipe explicitly documents Arabic normalization**: NFC +
  strip whitespace is baseline; Fable flagged that tashkeel/tatweel
  handling must be explicit. Publish a 5-line reference snippet in
  `/llms.txt` so agents can reproduce the hash.

### Divergences resolved
- **`.md` structure**: Neon wanted YAML frontmatter; Fable wanted plain
  markdown. Compromise: **short machine-readable provenance HEADER
  block** at top (3-4 lines, markdown-style, not YAML — carries URL,
  act, article, snapshot, hash, license), body, short footer. Both
  concerns satisfied: provenance in first 100 tokens (Neon RAG-chunk
  argument) + `.md` stays a readable document not a JSON-in-disguise
  (Fable).
- **`<details>` summary content**: keep crisp (act name + snapshot +
  AR-authoritative note); license token stays inside `<dl>` where
  closed-but-indexed content lives. Both reviewers agreed closed
  `<details>` IS indexed by crawlers; disagreement was cosmetic.
- **Sitemap policy for twins**: HTML in sitemap only. `.json` and
  `.md` discovered through `<link rel="alternate">` and `/llms.txt`.
  Fable's "`.md` in sitemap" rejected — risk of markdown cannibalising
  HTML search ranking is higher than discovery benefit.
- **KPI probe method**: combine both approaches — 20–25 prompts/month
  via search-enabled APIs (Perplexity Sonar, OpenAI/Anthropic web-
  search tools) for reproducible series + 5 prompts/quarter via
  **fresh logged-out** consumer chat UIs for ranking-drift sanity
  check. Both logged in `data/kpi_ai_cite.jsonl`.

### Blind spots absorbed
- **Bilingual EN/AR twin multiplication**: emit ONE canonical twin
  per logical article (bilingual JSON + bilingual MD), referenced
  from both EN and AR HTML pages. Not two twins per logical article.
  Explicit policy before codegen.
- **Hash recipe underspec for Arabic**: publish normalization recipe
  in `/llms.txt` with a 5-line Python snippet so agents can reproduce
  the hash independently.
- **Post-deploy smoke for twin fetchability**: extend `scripts/smoke.py`
  with 3 random-sample twin checks (200 + Content-Type + AR UTF-8).

### Single highest-leverage correction (from both reviewers, combined)
Add the **post-build fail-closed validator** in `release.py` before
anything else in b.3/b.4 lands. It catches the `<link rel="alternate">`
404 bug, the JSON-LD escape bug, the missing `boe_viewer_guid` case,
AND any future machine-layer regression — one 30-50 line validator
pays for itself after a single prevented incident, and it's the exact
pattern that worked for NZML-061 at the ingest side.
