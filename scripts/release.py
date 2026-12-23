"""Release wrapper: build → deploy_pages → smoke → Telegram notify.

Required gate before declaring a UI/content change done. Invokes existing scripts;
does not re-implement them.

Exit codes:
  0 — gates + build + deploy + smoke all passed
  1 — build failed
  2 — deploy failed
  3 — smoke failed
  4 — Telegram notify failed (release still counts as shipped)
  5 — ingest sanity gate failed (NZML-061; no --skip flag — fail-closed)
  6 — build sanity gate failed (NZML-065; no --skip flag — fail-closed)
"""
import argparse
import datetime
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PY_PROJECT = ROOT / ".venv" / "bin" / "python3"
PY_PLAYWRIGHT = pathlib.Path("/home/rumen/research/job-search/.venv/bin/python3")
BUILD = ROOT / "src" / "render" / "build.py"
DEPLOY = ROOT / "scripts" / "deploy_pages.py"
SMOKE = ROOT / "scripts" / "smoke.py"
INGEST_GATE = ROOT / "src" / "validate" / "ingest_sanity.py"
BUILD_GATE = ROOT / "src" / "validate" / "build_sanity.py"
TG = pathlib.Path("/home/rumen/send_tg.py")


def run(cmd: list[str], label: str) -> tuple[int, str]:
    print(f"\n── {label} ──")
    print(f"$ {' '.join(str(c) for c in cmd)}")
    r = subprocess.run(cmd, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    print(out)
    return r.returncode, out


def tg(msg: str) -> int:
    if not TG.exists():
        print(f"[warn] {TG} missing; skipping TG notify")
        return 0
    try:
        subprocess.run(["python3", str(TG), msg], check=True, timeout=30)
        return 0
    except Exception as e:
        print(f"[warn] TG notify failed: {e}")
        return 4


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-smoke", action="store_true", help="skip Playwright smoke")
    ap.add_argument("--dry-run", action="store_true", help="build + deploy-dry-run only")
    ap.add_argument("--no-tg", action="store_true", help="skip TG notification")
    args = ap.parse_args()

    started = datetime.datetime.now()

    # NZML-061 ingest sanity gate — fail-closed, no bypass flag by design.
    # Blocks publish if any registry entry mis-classifies, if any quarantined
    # act_id leaked into build.py BOE_ACTS, or if article counts drift.
    rc, _ = run([str(PY_PROJECT), str(INGEST_GATE)], "ingest_sanity_gate")
    if rc:
        if not args.no_tg:
            tg(f"❌ nizamlex release: INGEST GATE failed at {started:%Y-%m-%d %H:%M}")
        return 5

    rc, _ = run(["python3", str(BUILD)], "build")
    if rc:
        if not args.no_tg:
            tg(f"❌ nizamlex release: BUILD failed at {started:%Y-%m-%d %H:%M}")
        return 1

    # NZML-065 build sanity gate — fail-closed, between build and deploy.
    # File-count ceiling + delta guard + link-rel-alternate targets + JSON-LD
    # parse + json twin parse + isBasedOn URL well-formed.
    rc, _ = run([str(PY_PROJECT), str(BUILD_GATE)], "build_sanity_gate")
    if rc:
        if not args.no_tg:
            tg(f"❌ nizamlex release: BUILD GATE failed at {started:%Y-%m-%d %H:%M}")
        return 6

    deploy_cmd = [str(PY_PROJECT), str(DEPLOY)]
    if args.dry_run:
        deploy_cmd.append("--dry-run")
    rc, out = run(deploy_cmd, "deploy_pages")
    if rc:
        if not args.no_tg:
            tg(f"❌ nizamlex release: DEPLOY failed at {started:%Y-%m-%d %H:%M}")
        return 2

    # Extract deployment URL from deploy output if present
    dep_url = ""
    for line in out.splitlines():
        if line.startswith("url:"):
            dep_url = line.split(":", 1)[1].strip()
            break

    if args.dry_run:
        print("\n(dry-run) stopping before smoke.")
        return 0

    if args.skip_smoke:
        print("\n(skipping smoke by flag)")
        if not args.no_tg:
            tg(
                f"⚠️ nizamlex release shipped UNVERIFIED (smoke skipped) at "
                f"{started:%Y-%m-%d %H:%M}\n"
                f"deploy {dep_url or '(url not parsed)'}\n"
                "run scripts/smoke.py manually and confirm."
            )
    else:
        rc, _ = run([str(PY_PLAYWRIGHT), str(SMOKE)], "smoke")
        if rc:
            if not args.no_tg:
                tg(f"❌ nizamlex release: SMOKE failed at {started:%Y-%m-%d %H:%M}")
            return 3

    elapsed = (datetime.datetime.now() - started).total_seconds()
    msg = (
        f"✅ nizamlex release OK · {elapsed:.0f}s\n"
        f"start {started:%H:%M}\n"
        f"deploy {dep_url or '(url not parsed)'}\n"
        "https://nizamlex.com/"
    )
    print(f"\n── done ──\n{msg}")
    if not args.no_tg:
        return tg(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
