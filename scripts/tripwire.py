#!/usr/bin/env python3
"""Primary-source tripwire for nizamlex.com.

NZML-040 scope: generic URL hash watch, config-driven. Each entry in
data/tripwire_sources.json is fetched, hashed, and compared to its
baseline_sha256. Changes trigger a TG alert via send_tg.py.

Usage:
  scripts/tripwire.py                    # check all configured sources
  scripts/tripwire.py --set-baseline ID  # fetch once and store as baseline
  scripts/tripwire.py --dry              # fetch + compare, no TG, no config write
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import pathlib
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "data" / "tripwire_sources.json"
LOG = ROOT / "logs" / "tripwire.log"
SEND_TG = pathlib.Path("/home/rumen/send_tg.py")

USER_AGENT = "nizamlex-tripwire/1.0 (+https://nizamlex.com)"


def log(msg: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"{stamp} {msg}\n")
    print(msg)


def fetch(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def hash_bytes(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def tg_alert(text: str) -> None:
    if not SEND_TG.exists():
        log(f"[warn] send_tg not found at {SEND_TG}; cannot alert")
        return
    try:
        subprocess.run(["python3", str(SEND_TG), text], timeout=30, check=True)
    except subprocess.CalledProcessError as exc:
        log(f"[warn] send_tg failed: {exc}")
    except subprocess.TimeoutExpired:
        log("[warn] send_tg timed out")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set-baseline", metavar="ID", help="seed baseline_sha256 for the given source id")
    ap.add_argument("--dry", action="store_true", help="no TG alert, no config write")
    args = ap.parse_args()

    if not CONFIG.exists():
        log(f"[error] config missing: {CONFIG}")
        return 2
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    sources = cfg.get("sources") or []
    now_utc = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    changed_any = False
    for src in sources:
        sid = src.get("id", "?")
        url = (src.get("url") or "").strip()
        baseline = (src.get("baseline_sha256") or "").strip()
        if not url:
            log(f"[skip] {sid}: url empty (not yet configured)")
            continue
        try:
            blob = fetch(url)
        except Exception as exc:
            log(f"[error] {sid}: fetch failed: {exc}")
            continue
        h = hash_bytes(blob)
        src["last_checked_utc"] = now_utc
        if args.set_baseline == sid:
            src["baseline_sha256"] = h
            log(f"[baseline] {sid}: set to {h[:12]}… ({len(blob)} bytes)")
            continue
        if not baseline:
            log(f"[info] {sid}: no baseline yet (got {h[:12]}…) — run with --set-baseline {sid} to seed")
            continue
        if h != baseline:
            changed_any = True
            src["last_change_detected_utc"] = now_utc
            msg = (
                f"nizamlex tripwire: {sid}\n"
                f"URL: {url}\n"
                f"baseline: {baseline[:12]}…\n"
                f"new:      {h[:12]}…\n"
                f"size: {len(blob)} bytes\n"
                f"Investigate on boe.gov.sa; if legitimate, update data/tripwire_sources.json baseline."
            )
            log(f"[CHANGE] {sid}: {baseline[:12]}… → {h[:12]}… — alerting")
            if not args.dry:
                tg_alert(msg)
        else:
            log(f"[ok] {sid}: {h[:12]}… matches baseline")

    if not args.dry:
        CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2))

    return 1 if changed_any else 0


if __name__ == "__main__":
    sys.exit(main())
