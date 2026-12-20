# nizamlex.com — public Saudi tax reference site

## Purpose
Standalone domain for the Saudi tax-reference content. Replaces `naliev.com/studies/sa-tax/` as the primary URL;
the previous path keeps 301 redirects. Analog of "ConsultantPlus for Saudi tax law", focused on inbound via
SEO + AI-cite (vat.qa model).

Semantic: **Nizam** (نظام) = statute/regulation, **Lex** = law (universal). Brand-name not a government term
in isolation; see `docs/naming-and-reserved-words.md` for KSA reserved-word policy.

## Architecture (follows vat.qa pattern)
- Static site rendered to `site/`; served by Caddy from `/var/www/nizamlex.com`.
- Cloudflare proxy (orange cloud) in front, TLS terminated by Caddy (origin cert via ACME).
- Content origin: migrated from `~/projects/sa-tax-ref/` (16 acts + 726 article pages + 848 GSTC decisions +
  1 700 decision→article links). sa-tax-ref remains the authoring repo; nizamlex is the publication target.
- No backend; public pages only. Newsletter / form integration — out of scope v1.

## Data flow
```
sa-tax-ref (authoring)  →  build.py (rewrites URLs)  →  nizamlex/site/  →  deploy.sh  →  /var/www/nizamlex.com
```

## Commands
- Render from sa-tax-ref: `python3 scripts/build.py --source ~/projects/sa-tax-ref/site`
- Deploy to prod: `sudo scripts/deploy.sh` (needs sudo for rsync into /var/www; owner-run until karab sudo works for rumen)
- Local preview: `python3 -m http.server 8787 --directory site --bind 127.0.0.1`
- Daily tripwire (ZATCA + GSTC change watch): `scripts/tripwire.py`
- Weekly Cloudflare analytics: `scripts/weekly_cf_report.py` (needs `~/.config/cloudflare/nizamlex.env`)
- Tests: `python3 -m unittest discover tests -q`

## Secrets (per-domain, never committed)
- `~/.config/cloudflare/nizamlex.env` — `CF_API_TOKEN` + `CF_ZONE_ID` (read-only Analytics + Cache purge + DNS)
- `~/.config/vatqa/gsc-key.json` — reusable GSC service account; add nizamlex property in Search Console UI
  after launch, grant `vatqa-gsc-reader@gtrendsapi-509219` Restricted user.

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

## Publishing policy
- Deploy from an interactive Claude session on explicit "деплой nizamlex" command — never from cron.
- Cron does: data refresh (daily), change detection (tripwire), weekly analytics. Not deploy.

## Monitoring
- Daily tripwire (ZATCA Gazette + GSTC compendium checksum) — TG alert on content change only.
- Weekly Cloudflare analytics summary (traffic + top queries) — Monday via `nizamlex.env` token.
- Site uptime — Caddy + CF default; add explicit uptime monitor if GSC shows crawl errors.

## Brand constraints
- Domain is **neutral brand**, not gov-adjacent. Must never claim affiliation with ZATCA / GSTC / government.
- Paid legal advice tier is OUT until a KSA-licensed partner is onboarded and AML-registered (owner decision).

## Project context references
- Original authoring project: `~/projects/sa-tax-ref/`
- Content migration log: `.claude/MEMORY.md` section "migration-naliev-to-nizamlex"
- Domain-setup trail: `docs/dns-and-cf-setup.md`
- Caddy block: `ops/caddy-nizamlex.conf.snippet` (owner installs with root)
