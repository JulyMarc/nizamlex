"""Ad-hoc GSC query for nizamlex.com. No cron.

Usage:
  .venv/bin/python3 scripts/gsc_query.py                       # last 7 days, top queries
  .venv/bin/python3 scripts/gsc_query.py --days 28             # custom window
  .venv/bin/python3 scripts/gsc_query.py --dim page            # group by page
  .venv/bin/python3 scripts/gsc_query.py --dim country         # by country
  .venv/bin/python3 scripts/gsc_query.py --dim query --limit 25
  .venv/bin/python3 scripts/gsc_query.py --coverage            # sitemap status + indexed pages
"""
import argparse
import datetime
import json

from google.oauth2 import service_account
from googleapiclient.discovery import build

KEY = "/home/rumen/.config/vatqa/gsc-key.json"
PROPERTY = "sc-domain:nizamlex.com"
SCOPE_SEARCH = ["https://www.googleapis.com/auth/webmasters.readonly"]


def service():
    creds = service_account.Credentials.from_service_account_file(KEY, scopes=SCOPE_SEARCH)
    return build("searchconsole", "v1", credentials=creds, cache_discovery=False)


def query_search_analytics(svc, days: int, dim: str, limit: int) -> list[dict]:
    end = datetime.date.today()
    start = end - datetime.timedelta(days=days)
    body = {
        "startDate": start.isoformat(),
        "endDate": end.isoformat(),
        "dimensions": [dim],
        "rowLimit": limit,
    }
    r = svc.searchanalytics().query(siteUrl=PROPERTY, body=body).execute()
    return r.get("rows", [])


def print_rows(rows: list[dict], dim: str) -> None:
    if not rows:
        print("(no rows — too early, or 0 traffic in window)")
        return
    hdr = f"{dim:40s}  {'clicks':>7s}  {'impr':>7s}  {'ctr':>6s}  {'pos':>5s}"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        key = (r.get("keys") or [""])[0][:40]
        clicks = int(r.get("clicks", 0))
        impr = int(r.get("impressions", 0))
        ctr = r.get("ctr", 0) * 100
        pos = r.get("position", 0)
        print(f"{key:40s}  {clicks:7d}  {impr:7d}  {ctr:5.1f}%  {pos:5.1f}")


def coverage(svc) -> None:
    print("--- sitemaps ---")
    sm = svc.sitemaps().list(siteUrl=PROPERTY).execute()
    for s in sm.get("sitemap", []):
        print(
            f"  {s.get('path')}  lastSubmitted={s.get('lastSubmitted','?')[:10]}  "
            f"warnings={s.get('warnings','0')}  errors={s.get('errors','0')}  "
            f"contents={s.get('contents') or []}"
        )
    print("\n--- inspection: article 1 index status ---")
    # Index inspection API — may require slightly different scope; try, degrade gracefully
    try:
        insp = (
            svc.urlInspection()
            .index()
            .inspect(
                body={
                    "inspectionUrl": "https://nizamlex.com/en/sa/vat/law/article-1/",
                    "siteUrl": PROPERTY,
                }
            )
            .execute()
        )
        print(json.dumps(insp.get("inspectionResult", {}), indent=2)[:500])
    except Exception as e:
        print(f"(url inspection failed: {e})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--dim", choices=["query", "page", "country", "device", "date"], default="query")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--coverage", action="store_true", help="show sitemap + index status instead of analytics")
    args = ap.parse_args()

    svc = service()
    if args.coverage:
        coverage(svc)
        return
    rows = query_search_analytics(svc, args.days, args.dim, args.limit)
    print(f"nizamlex.com · last {args.days} days · top {args.limit} by {args.dim}")
    print_rows(rows, args.dim)


if __name__ == "__main__":
    main()
