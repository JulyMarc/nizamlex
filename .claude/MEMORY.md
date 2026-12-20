# MEMORY — nizamlex.com

**Status (2026-12-20):** LIVE at https://nizamlex.com on Cloudflare Pages.
Phase 1 complete — VAT Law M/113 published (53 articles × EN + AR,
154 GSTC decisions, ConsultantPlus-style single-page law view + per-article
permalinks). Current `main @ 3943ea8`.

## Phase
Phase 1 shipped. Next = Week-2 pipeline hardening (NZML-018 pdftotext coverage,
NZML-013 build tests) → Phase 2A (VAT IR + GCC VAT Agreement + RETT +
E-invoicing + GSTC rules, ~192 articles, all text-layer acts).

## Hosting / architecture
- **Serving**: Cloudflare Pages project `nizamlex` (Direct Upload via
  `scripts/deploy_pages.py` — wrangler-free blake3-hashed client using cf-write).
- **DNS**: `nizamlex.com` and `www.nizamlex.com` are CNAMEs → `nizamlex.pages.dev`,
  both proxied (orange cloud).
- **Caddy block** in `/etc/caddy/Caddyfile` for nizamlex.com is orphaned since
  2026-12-20 (not in DNS path). Decom tracked as NZML-032 (owner root).
  `/var/www/nizamlex.com/` also orphaned. No urgency to remove; harmless.
- **TLS/HSTS**: Universal SSL via CF Pages. HSTS enabled zone-level
  (`/zones/{id}/settings/security_header`) — `max-age=31536000; includeSubDomains; preload`.
- **Cert renewal (karab Caddy)**: moot now that DNS no longer points to karab.

## Security headers (all 5 live, verified 2026-12-20)
- HSTS — zone-level setting (see above).
- Content-Security-Policy + Permissions-Policy — zone Transform Rules
  ruleset `d8926d803448483a86303adeb6071483`, phase `http_response_headers_transform`.
  CF Pages Direct Upload API serves `_headers` as a static asset instead of
  processing it as config, so Transform Rules is the active mechanism — do not
  rely on `_headers` for header policy on this site.
- CSP allows CF Web Analytics beacon: `script-src 'self' static.cloudflareinsights.com`,
  `connect-src 'self' cloudflareinsights.com static.cloudflareinsights.com`.
- X-Content-Type-Options + Referrer-Policy — CF Pages default response headers.

## Analytics
- **Cloudflare Web Analytics**: enabled 2026-12-20. Beacon token
  `53d750ba97a44411b53c78697f8afdab` (site tag, not a secret), snippet inlined
  in `<head>` by `build.py`. RUM POSTs to `cloudflareinsights.com/cdn-cgi/rum`
  verified via Playwright; 0 CSP violations on live.
- **Google Search Console**: `sc-domain:nizamlex.com` verified via TXT
  `google-site-verification=fkYAbadUIGQa6bxvaS_-cI_AU1w_BiCKP6Q-6gz6kSQ`.
  Service account `vatqa-gsc-reader@gtrendsapi-509219.iam.gserviceaccount.com`
  granted Restricted role. Sitemap submitted (270 URLs, 0 warnings/errors).
  Ad-hoc queries via `scripts/gsc_query.py` (reads `~/.config/vatqa/gsc-key.json`).

## Build & deploy pipeline
- `src/render/build.py` → `site/` (273 HTML, static css/js, favicon,
  sitemap, robots.txt, llms.txt, `_redirects`, `_headers` placeholder).
  Content-hash cache-busting on `/static/*.css`/`*.js`.
- `scripts/deploy_pages.py` → Direct Upload to Pages via cf-write.
- `scripts/smoke.py` → Playwright-based 18-check gate (9 page types ×
  desktop/mobile): overflow, empty containers, broken anchors, title brand,
  clipped text.
- `scripts/release.py` wrapper: build → deploy → smoke → optional TG notify.
  25 s end-to-end measured. `--skip-smoke` triggers TG "unverified" warning.
- Required for any UI/CSS change per project CLAUDE.md UI-discipline rule.

## Content pipeline (VAT Law M/113 as shipped)
- AR extracted from ZATCA PDF via Claude vision (each page → PNG → vision
  transcription). Cross-checked by two independent AI models (Claude + Gemini);
  no human legal review.
- EN translations from `~/projects/sa-tax-ref/` enriched data (sa-tax-ref itself
  frozen; nizamlex is the publication target, not authoring).
- Numeric-diff validator (`src/validate/numeric_diff.py`) compares vision
  numbers to pdftotext. Current pdftotext splitter catches 32/53 ordinals
  (NZML-018 raises to 53/53 before Phase 2A).
- BiDi linters (`src/validate/bidi_linters.py`) — 9 rules; 51/53 clean on
  VAT Law; 2 lam-alif false positives on words like «الالتزامات».
- Art 53 extraction fix 2026-12-20: body previously included page footer
  footnote (royal decrees 25771 / 26540) that belonged to Ch. 17, not art 53.
  Footnote text now stashed in a separate `footnote` field; body is the two
  real commencement paragraphs.

## Decisions log
| Date | Decision | Why |
|---|---|---|
| 2026-12-20 am | Variant A (Caddy on karab, not GH Pages) for first launch | Same pattern as vat.qa; owner permission already in hand |
| 2026-12-20 am | Option 1 (migrate sa-tax-ref content, not re-author) | Content already validated; naliev becomes 301 |
| 2026-12-20 pm | Migrate to CF Pages immediately (reverse am decision) | Fable architecture review called karab-Caddy a category error for static content; owner confirmed migrate-now |
| 2026-12-20 pm | Drop NZML-010 (weekly CF analytics report) | Fable: ritual on zero traffic; GSC manual check sufficient |
| 2026-12-20 pm | Drop NZML-019 (BibTeX/APA cite variants) | Legal readers don't cite BibTeX; plain-text + copy is enough |
| 2026-12-20 pm | Transform Rules instead of `_headers` for CSP + Permissions-Policy | CF Pages Direct Upload doesn't process `_headers`; owner expanded cf-write with Zone:Transform Rules:Edit |

## Hard constraints (do not violate without owner re-approval)
- Not legal/tax advice. KSA Law of Legal Profession.
- Not affiliated with any gov body (disclaimer on every page).
- No PII capture; read-only reference.
- No automated republishing of GSTC decision full text beyond fair-use
  citation + direct source link.
- Deploy only from interactive session; cron never deploys.
- Any UI/CSS change needs `scripts/smoke.py` pass + screenshots reviewed
  before declaring done (CLAUDE.md UI-discipline section).
- Grep-on-HTML is not visual verification.

## Cross-project links
- Authoring repo: `~/projects/sa-tax-ref/` (frozen; nizamlex consumes enriched
  data from there, does not write back).
- Pattern reference: `~/research/qatar-vat/` (vat.qa — original Caddy pattern;
  nizamlex has diverged to Pages).
- Reports:
  - `~/reports/nizamlex-architecture-review-2026-12-20/` (Fable, migrate-to-Pages)
  - `~/reports/nizamlex-ux-review-2026-12-20/` (Fable, UX feedback validation)
  - `~/reports/nizamlex-backlog-review-2026-12-20/` (Fable, backlog priorities)
  - `~/reports/nizamlex-week1-fable-2026-12-20/` (Fable, week-1 artefact review)
- Owner queue pointer: `~/.claude/projects/-/memory/OWNER-QUEUE.md`
  section "Nizamlex Week-1 (20.12)".
