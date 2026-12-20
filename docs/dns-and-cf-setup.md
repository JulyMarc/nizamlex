# DNS + Cloudflare setup — nizamlex.com

## State 2026-12-20

- Domain: nizamlex.com (purchased by owner 2026-12-20).
- Registrar: — (ask owner; registered through Cloudflare if "Buy Domain", else via Namecheap / other).
- Nameservers: `aria.ns.cloudflare.com`, `sid.ns.cloudflare.com` (verified by `dig`).
- Cloudflare zone: created. A-records pending owner.
- Karab public IP: **167.179.72.182** (Vultr Tokyo, verified via ifconfig.me).

## A-records to add (owner)

| Name | Type | Target | Proxy | TTL |
|---|---|---|---|---|
| `@` | A | 167.179.72.182 | Proxied 🟠 | Auto |
| `www` | A | 167.179.72.182 | Proxied 🟠 | Auto |

## API token to create (owner)

- Scope: Zone resources = Specific zone `nizamlex.com` only.
- Permissions:
  - Zone — Zone — Read
  - Zone — DNS — Edit
  - Zone — Analytics — Read
  - Zone — Cache Purge — Purge
- Client IP filter: (optional) 167.179.72.182
- Stored at: `~/.config/cloudflare/nizamlex.env` mode 600, owned by rumen.

## Env file format

```
# ~/.config/cloudflare/nizamlex.env
CF_API_TOKEN=...
CF_ZONE_ID=...
```

Zone ID is on the CF Dashboard main page for nizamlex.com (right-hand panel). If missing, Claude can resolve
via `curl "https://api.cloudflare.com/client/v4/zones?name=nizamlex.com" -H "Authorization: Bearer $CF_API_TOKEN"`.

## First cert issuance with Caddy

Caddy will attempt ACME HTTP-01, which fails through CF proxy. Simplest path:

1. In CF Dashboard, set `nizamlex.com` and `www.nizamlex.com` proxy to **DNS only** (gray cloud).
2. Install Caddy block (`ops/caddy-nizamlex.conf.snippet`), validate, reload:
   ```bash
   sudo caddy validate --config /etc/caddy/Caddyfile
   sudo systemctl reload caddy
   ```
3. Watch Caddy log for successful cert acquisition:
   ```bash
   sudo journalctl -u caddy -n 50 --no-pager | grep -i "certificate obtained"
   ```
4. Switch CF proxy back to **Proxied** (orange cloud).

Long-term: migrate to ACME-DNS via `caddy-dns/cloudflare` module so re-issuance works while proxied.

## GSC property registration (owner)

After site is reachable at `https://nizamlex.com`:

1. Open Google Search Console → Add property → **Domain property** (preferred) or **URL-prefix property**.
2. Verify via DNS TXT record (CF supports this automatically for Domain property).
3. Grant service account `vatqa-gsc-reader@gtrendsapi-509219.iam.gserviceaccount.com` as **Restricted user**.
4. Submit `https://nizamlex.com/sitemap.xml`.
5. Confirm indexing starts within 1-3 days via Coverage report.

## 301 redirect plan (naliev → nizamlex)

Legacy URL `naliev.com/studies/sa-tax/*` must 301 to `nizamlex.com/*` to preserve SEO equity.

- `naliev.com` is served from `JulyMarc/julymarc.github.io` (GitHub Pages). No server-side 301 available.
- Options:
  - **(a) Jekyll `jekyll-redirect-from` plugin** — adds client-side `<meta http-equiv="refresh">` plus
    canonical header; preserves PageRank (~90%) but not perfect 301.
  - **(b) Cloudflare Worker** on `naliev.com/studies/sa-tax/*` — true 301, needs naliev.com behind CF (already
    behind CF — `aria/sid.ns.cloudflare.com`). Worker ~ 10 lines.
  - **(c) `.htaccess` equivalent** — not available on GH Pages.

**Recommended: option (b)** — proper 301 via Cloudflare Worker. Script template:

```js
// Cloudflare Worker: redirect /studies/sa-tax/* to nizamlex.com/*
export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (url.pathname.startsWith("/studies/sa-tax/")) {
      const target = "https://nizamlex.com" + url.pathname.replace("/studies/sa-tax", "") + url.search;
      return Response.redirect(target, 301);
    }
    return fetch(request);
  }
};
```

Bind in Workers → Routes: `naliev.com/studies/sa-tax/*`.

Implementation deferred until nizamlex is live and stable (~ 1-2 weeks of own-traffic baseline).
