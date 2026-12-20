# MEMORY — nizamlex.com

**Status (2026-12-20):** LIVE at https://nizamlex.com with placeholder content; Caddy serving + CF proxy ON + LE cert installed.

## Phase
Launched, pre-content. Next: migrate sa-tax-ref content (~23 MB static site) with URL rewrites from
naliev.com/studies/sa-tax/ → nizamlex.com/.

## Architecture note (2026-12-20, after Fable review)

**Выбор Caddy-на-karab для nizamlex был ошибкой.** Статический контент без server-side логики → Cloudflare Pages
(zero root, zero origin, Universal SSL, деплой через `cf-write` token API). Fable: «токен был не удобством, а
спецификацией — operations через API-plane, shell — исключение». Full Fable: `~/reports/nizamlex-architecture-review-2026-12-20/fable-review.json`.

**Что делаем:** ничего не ломать сегодня. nizamlex остаётся на karab-Caddy пока владелец не скажет «ок, переноси». План
миграции на Pages — отдельная задача с нулём действий владельца (upload через API + custom domain + DNS — всё через
cf-write). Mortvy Caddy-блок вычищается при следующей естественной root-сессии.

**Pending:** первое DNS-01 renewal ~2027-02-18 (60 дней от issuance 2026-12-20). Поставить watchdog check в логи Caddy
на эту дату — НЕ грузить владельца преждевременным test-subdomain ТЗ.

## Security headers (2026-12-20)
- HSTS enabled zone-level (`/zones/{id}/settings/security_header`) with max-age 31536000, includeSubDomains, preload.
- CSP + Permissions-Policy set via zone Transform Rules (phase `http_response_headers_transform`, ruleset id `d8926d803448483a86303adeb6071483`). CF Pages Direct Upload API serves the `_headers` file as a static asset instead of processing it as config, so Transform Rules is the active mechanism — do not rely on `_headers` for header policy on this site.
- nosniff + referrer-policy come from CF Pages default response headers.
- All 5 headers verified on live: see `curl -sI https://nizamlex.com/en/` output in session 2026-12-20.

## Launch log (2026-12-20)
- cf-readonly + cf-write tokens issued (1y / 90d TTL, IPv4-bound 167.179.72.182).
- All 5 CF zones visible via cf-readonly; vat.qa weekly_cf_report migrated.
- nizamlex.com A-records → 167.179.72.182, proxy toggled off → on (flip via cf-write API).
- Caddy block appended to /etc/caddy/Caddyfile (snippet in ops/caddy-nizamlex.conf.snippet).
- /var/www/nizamlex.com/ owned rumen:caddy; /var/log/caddy/ owned caddy:caddy.
- ACME HTTP-01 failed first run due to UFW (port 80 only allowed from CF ranges). Temporarily opened
  `ufw allow 80/tcp` → cert issued 18:34 → removed temp rule. UFW now back to CF-only for port 80.
- Pitfall for future ACME re-issuance: Caddy will renew ~60 days from now; if still proxy ON + UFW
  CF-only, renewal via HTTP-01 fails. Options: (a) temporary `ufw allow 80/tcp` window during renewal
  (b) install caddy-dns/cloudflare plugin for DNS-01 (persistent fix). See docs/dns-and-cf-setup.md.

## What exists
- Scaffold `/home/rumen/projects/nizamlex/` (git init, main branch).
- `CLAUDE.md` with purpose + commands + rules.
- Empty `scripts/`, `content/`, `site/`, `tests/`, `ops/`, `data/`, `docs/`.

## Owner actions pending (before go-live)
1. Add A-records `@` and `www` → `167.179.72.182` with proxy ON in Cloudflare Dashboard.
2. Create CF API token scoped to `nizamlex.com` (Zone:Read, DNS:Edit, Analytics:Read, Cache Purge:Purge) and
   deliver to Claude → `~/.config/cloudflare/nizamlex.env` (mode 600).
3. Confirm "migrate sa-tax-ref content to nizamlex root" direction (owner confirmed 2026-12-20).

## Agent actions pending (after owner actions land)
4. Build URL-rewrite pipeline `scripts/build.py --source ~/projects/sa-tax-ref/site` → outputs to `site/`
   with canonical `https://nizamlex.com/...` and relative CSS path `/static/style.css`.
5. Add Caddy block for `nizamlex.com, www.nizamlex.com` with root `/var/www/nizamlex.com` and ACME origin cert.
6. Deploy to `/var/www/nizamlex.com` once DNS propagates and Caddy reloads (needs root).
7. Install 301 redirects on `naliev.com/studies/sa-tax/*` → `nizamlex.com/*` (requires julymarc.github.io edit).
8. Register nizamlex.com property in Google Search Console, grant service account.
9. Submit sitemap.xml to GSC.
10. Write `scripts/tripwire.py` (adapt from qatar-vat) + install daily cron.
11. Write `scripts/weekly_cf_report.py` (adapt from qatar-vat) + install weekly cron.

## Decisions log
| Date | Decision | Why |
|---|---|---|
| 2026-12-20 | Variant A (Caddy on karab, not GH Pages) | Same pattern as vat.qa; full cycle without session; $0 recurring |
| 2026-12-20 | Option 1 (migrate sa-tax-ref content) | Content already built (411 tests pass); no duplication; naliev path becomes 301 |
| 2026-12-20 | Brand = Nizamlex, not a gov term | nizam common word; lex universal; combined ≠ gov entity; `docs/naming-and-reserved-words.md` audit passed |

## Hard constraints (do not violate without owner re-approval)
- Not legal/tax advice. KSA Law of Legal Profession.
- Not affiliated with any gov body.
- No PII capture; read-only reference.
- No automated republishing of GSTC decision full text beyond fair-use citation + direct source link.
- Deploy only from interactive session; cron never deploys.

## Cross-project links
- Authoring repo: `~/projects/sa-tax-ref/` (will keep producing content, nizamlex consumes from `site/`)
- Pattern reference: `~/research/qatar-vat/` (vat.qa, same architecture)
- Dark theme shared stylesheet: `~/projects/sa-tax-ref/site/static/style.css`
