# nizamlex.com — public Saudi tax reference site

## Purpose
Standalone domain for the Saudi tax-reference content. Replaces `naliev.com/studies/sa-tax/` as the primary URL;
the previous path keeps 301 redirects. Analog of "ConsultantPlus for Saudi tax law", focused on inbound via
SEO + AI-cite (vat.qa model).

Semantic: **Nizam** (نظام) = statute/regulation, **Lex** = law (universal). Brand-name not a government term
in isolation; see `docs/naming-and-reserved-words.md` for KSA reserved-word policy.

## Architecture
- Static site rendered to `site/` by `src/render/build.py`; hosted on **Cloudflare Pages** (project `nizamlex`,
  Direct Upload via `scripts/deploy_pages.py` using `cf-write` token, wrangler-free).
- Cloudflare proxy (orange cloud) + Universal SSL + zone-level HSTS; CSP and Permissions-Policy enforced via
  CF Zone Transform Rules (CF Pages Direct Upload serves `_headers` as a static file rather than config).
- Content origin: migrated incrementally from `~/projects/sa-tax-ref/` (frozen authoring repo; nizamlex is the
  publication target). Phase 1 ships VAT Law M/113 (53 articles EN + AR, 154 GSTC decision summaries).
- No backend; public read-only pages only.

## Data flow
```
data/extracted/*.json  →  src/render/build.py  →  site/  →  scripts/release.py (deploy_pages + smoke)  →  CF Pages
```

## Commands
- Build static site: `python3 src/render/build.py`
- Full release (build → CF Pages deploy → Playwright smoke → TG notify): `python3 scripts/release.py`
- Dry-run release (no prod deploy): `python3 scripts/release.py --dry-run --no-tg`
- Local preview: `python3 -m http.server 8787 --directory site --bind 127.0.0.1`
- Visual smoke test (local): `/home/rumen/research/job-search/.venv/bin/python3 scripts/smoke.py --local`
- Validators: `python3 src/validate/numeric_diff.py` and `python3 src/validate/bidi_linters.py`
- Ad-hoc GSC query: `python3 scripts/gsc_query.py` (reads `~/.config/vatqa/gsc-key.json`)
- Unit tests: `python3 -m unittest discover tests -v`

## Secrets (per-domain, never committed)
- `~/.config/cloudflare/` — `cf-readonly` and `cf-write` tokens (IPv4-bound; DNS, Pages, Transform Rules)
- `~/.config/vatqa/gsc-key.json` — reusable GSC service account (`vatqa-gsc-reader@gtrendsapi-509219`, Restricted role on `sc-domain:nizamlex.com`).

## Hard rules
- **No automated republishing of ZATCA/GSTC artifact text beyond article-level citation** — every page links
  back to the official primary source; `llms.txt` already lists provenance pattern from sa-tax-ref.
- **No PII, no client-facing storage** — site is read-only reference; contact form writes only to email.
- **Not affiliated with ZATCA / GSTC / Bureau of Experts**; disclaimer on every page.
- **Not legal or tax advice**: KSA Law of Legal Profession restricts advice-giving to licensed advisors.
  v1 stays strictly reference-informational; signed memos (Y2) require licensed partner-of-record.
- **Reserved words audit**: `docs/naming-and-reserved-words.md` lists KSA MCI-restricted terms. If a new
  section ever uses "wazir / marsum / sharia" in a product context, re-audit before publish.

## UI / CSS change discipline (learned 2026-12-20)
- A UI or CSS change is NOT done until `scripts/smoke.py` has run, screenshots
  are reviewed with the Read tool, and the deployed pages visually match the
  intent in both desktop (1280) and mobile (375) viewports — both EN and AR.
- Grepping the served HTML is insufficient; it caught zero of the real issues
  (slipping `.name`/`.count`, missing grid on `.law-layout`, default `<ul>` bullets).
- Any CSS/JS asset URL in `head()` must carry `?v=<content-hash>` so CF edge
  and browser caches invalidate on content change (CF default `max-age=14400`
  on static assets otherwise freezes the old stylesheet for 4 hours).
- After rebuild + rsync, purge CF: `curl -X POST .../zones/$CF_ZONE_NIZAMLEX/purge_cache
  -H "Authorization: Bearer $CF_API_TOKEN" --data '{"purge_everything":true}'`
  with `cf-write.env` (variable is `CF_API_TOKEN`, not `CF_API_TOKEN_WRITE`).

## GSTC decisions republication policy (NZML-037, 2026-12-21)
Policy change: publish full verbatim AR text of GSTC decisions (previously
summary + keywords only). Legal basis + full rules in
`docs/decision-policy-m169.md` (was `-m41` until 2026-12-23; M/41 was
repealed in 2026 by M/169). Citation anchored in
`data/acts_registry.yaml.references.copyright_exception_official_texts`
as single source of truth. Key points for agents:
- Full-text AR only from sources that passed sa-tax-ref's `pdpl_redactor.py`
  with residual-name count of 0 (`verified_vat_decisions.jsonl`).
- EN body: unofficial machine translation only, with visible per-page notice.
  Arabic original always prevails on discrepancy.
- Attribution on every decision page: compendium volume + year + direct PDF
  link + decision-ID + SHA256 of archived source.
- Per-decision pages only; never mirror a full compendium PDF.
- Rollback triggers (any = 24-hour revert to summary-mode, no debate):
  written notice from ZATCA / GSTC / MOJ / Bureau of Experts; notice from
  a KSA-licensed lawyer representing an affected party; discovery of
  un-redacted PII on a live page; regulatory change narrowing republishable
  content or compendium terms.
- Rollback mechanism: replace full-text page with its short-summary
  counterpart, keep URL, log in Updates + ARCHIVE.md.
- Citation gate closed 2026-12-23: operative clause is **M/169 Art 4 ¶2**
  (verbatim AR text + SHA-256 + Umm Al-Qura primary-source URL recorded in
  `data/acts_registry.yaml.references.copyright_exception_official_texts`
  and `docs/decision-policy-m169.md`). BOE direct re-verification via
  Jeddah VM still pending (`pending_jeddah_confirmation: true` in YAML) —
  not blocking, since Umm Al-Qura is the gazette of record and four
  law-firm summaries triangulate on the substance.

## Publishing policy
- Deploy from an interactive Claude session on explicit "деплой nizamlex" command — never from cron.
- Cron does: data refresh (daily), change detection (tripwire), weekly analytics. Not deploy.

## Monitoring
- **Cloudflare Web Analytics** (RUM beacon in `<head>`).
- **Google Search Console** (`sc-domain:nizamlex.com`), queried ad-hoc via `scripts/gsc_query.py` (weekly CF analytics cron dropped per `NZML-010`).
- Daily tripwire (`NZML-009`) deferred 2–4 weeks; VAT law changes are rare.

## Brand constraints
- Domain is **neutral brand**, not gov-adjacent. Must never claim affiliation with ZATCA / GSTC / government.
- Paid legal advice tier is OUT until a KSA-licensed partner is onboarded and AML-registered (owner decision).

## Project context references
- Original authoring project: `~/projects/sa-tax-ref/` (frozen)
- Current state & decisions: `.claude/MEMORY.md` and `.claude/BACKLOG.md`
- Domain-setup trail: `docs/dns-and-cf-setup.md`
- Reserved-words audit: `docs/naming-and-reserved-words.md`
