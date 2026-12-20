"""CF Pages Direct Upload deploy for nizamlex.

Mimics wrangler-pages-deploy without npm/node: computes blake3 hash of each
file in `site/`, checks what CF already has, uploads missing assets, creates
a deployment.

Requires venv: `blake3`, `httpx`.
Reads `CF_API_TOKEN` and account id from `~/.config/cloudflare/cf-write.env`.
"""
import argparse
import base64
import hashlib
import json
import mimetypes
import os
import pathlib
import sys
import time
from typing import Iterable

import blake3
import httpx

API = "https://api.cloudflare.com/client/v4"
ACCOUNT_ID = "5df332b7a5b56ea44aae404bda20bda8"
PROJECT = "nizamlex"
MAX_ASSET_COUNT_PER_UPLOAD = 5000
MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MB per upload call per CF limit
MAX_FILE_BYTES = 25 * 1024 * 1024     # 25 MB single file limit


def load_token() -> str:
    env_path = pathlib.Path.home() / ".config" / "cloudflare" / "cf-write.env"
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if line.startswith("CF_API_TOKEN="):
            return line.split("=", 1)[1].strip('"').strip("'")
    sys.exit("CF_API_TOKEN not found in cf-write.env")


def walk_files(root: pathlib.Path) -> Iterable[pathlib.Path]:
    for p in root.rglob("*"):
        if p.is_file() and not any(part.startswith(".") for part in p.relative_to(root).parts):
            yield p


def file_hash(path: pathlib.Path) -> str:
    """Wrangler-compatible hash: blake3(content + extension), hex, 32 chars."""
    content = path.read_bytes()
    ext = path.suffix.lstrip(".")
    h = blake3.blake3()
    h.update(content)
    h.update(ext.encode())
    return h.hexdigest()[:32]


def get_upload_token(client: httpx.Client, api_token: str) -> str:
    r = client.get(
        f"{API}/accounts/{ACCOUNT_ID}/pages/projects/{PROJECT}/upload-token",
        headers={"Authorization": f"Bearer {api_token}"},
    )
    r.raise_for_status()
    body = r.json()
    if not body.get("success"):
        sys.exit(f"upload-token failed: {body.get('errors')}")
    return body["result"]["jwt"]


def check_missing(client: httpx.Client, jwt: str, hashes: list[str]) -> set[str]:
    missing: set[str] = set()
    for i in range(0, len(hashes), MAX_ASSET_COUNT_PER_UPLOAD):
        chunk = hashes[i : i + MAX_ASSET_COUNT_PER_UPLOAD]
        r = client.post(
            f"{API}/pages/assets/check-missing",
            headers={"Authorization": f"Bearer {jwt}", "Content-Type": "application/json"},
            json={"hashes": chunk},
        )
        r.raise_for_status()
        body = r.json()
        if not body.get("success"):
            sys.exit(f"check-missing failed: {body.get('errors')}")
        missing.update(body["result"])
    return missing


def upload_assets(
    client: httpx.Client,
    jwt: str,
    api_token: str,
    files_by_hash: dict[str, pathlib.Path],
    missing: set[str],
) -> None:
    to_upload = [(h, files_by_hash[h]) for h in missing]
    print(f"uploading {len(to_upload)} new assets ...")

    batch: list[dict] = []
    batch_bytes = 0
    batched = 0

    def flush():
        nonlocal batch, batch_bytes, batched
        if not batch:
            return
        tries = 0
        while True:
            tries += 1
            try:
                r = client.post(
                    f"{API}/pages/assets/upload",
                    headers={
                        "Authorization": f"Bearer {jwt}",
                        "Content-Type": "application/json",
                    },
                    json=batch,
                    timeout=120.0,
                )
                r.raise_for_status()
                body = r.json()
                if not body.get("success"):
                    raise RuntimeError(f"upload failed: {body.get('errors')}")
                batched += len(batch)
                print(f"  ·  uploaded batch of {len(batch)} ({batch_bytes/1024:.0f} KB)  total {batched}")
                batch = []
                batch_bytes = 0
                return
            except (httpx.ReadTimeout, httpx.ReadError, RuntimeError) as e:
                if tries >= 3:
                    sys.exit(f"upload retry exhausted: {e}")
                time.sleep(2 * tries)
                # refresh jwt in case it expired
                jwt_new = get_upload_token(client, api_token)
                if jwt_new != jwt:
                    nonlocal_jwt(jwt_new)

    jwt_holder = {"v": jwt}
    def nonlocal_jwt(new):
        jwt_holder["v"] = new

    for h, path in to_upload:
        content = path.read_bytes()
        if len(content) > MAX_FILE_BYTES:
            sys.exit(f"file {path} exceeds 25 MB limit")
        entry = {
            "key": h,
            "value": base64.b64encode(content).decode(),
            "metadata": {
                "contentType": (mimetypes.guess_type(str(path))[0] or "application/octet-stream")
            },
            "base64": True,
        }
        # len(value in JSON) ≈ 4/3 of raw
        entry_bytes = int(len(content) * 1.4) + 500
        if batch and (len(batch) >= MAX_ASSET_COUNT_PER_UPLOAD or batch_bytes + entry_bytes > MAX_UPLOAD_BYTES):
            flush()
        batch.append(entry)
        batch_bytes += entry_bytes
    flush()


def create_deployment(
    client: httpx.Client,
    api_token: str,
    manifest: dict[str, str],
    branch: str,
) -> dict:
    # multipart/form-data; the API expects "manifest" (JSON string) field
    files = {
        "manifest": (None, json.dumps(manifest), "application/json"),
    }
    data = {"branch": branch}
    r = client.post(
        f"{API}/accounts/{ACCOUNT_ID}/pages/projects/{PROJECT}/deployments",
        headers={"Authorization": f"Bearer {api_token}"},
        files=files,
        data=data,
        timeout=180.0,
    )
    r.raise_for_status()
    body = r.json()
    if not body.get("success"):
        sys.exit(f"deployment failed: {body.get('errors')}")
    return body["result"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="site", help="directory to deploy")
    ap.add_argument("--branch", default="main", help="Pages branch (production: main)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = pathlib.Path(args.dir).resolve()
    if not root.is_dir():
        sys.exit(f"dir not found: {root}")

    files = list(walk_files(root))
    print(f"scanning {len(files)} files under {root} ...")

    manifest: dict[str, str] = {}
    files_by_hash: dict[str, pathlib.Path] = {}
    for p in files:
        rel = "/" + str(p.relative_to(root)).replace(os.sep, "/")
        h = file_hash(p)
        manifest[rel] = h
        files_by_hash[h] = p
    hashes = sorted(files_by_hash.keys())
    print(f"unique hashes: {len(hashes)} (for {len(files)} files)")

    if args.dry_run:
        print("--- dry-run manifest (first 10) ---")
        for k in list(manifest.keys())[:10]:
            print(f"  {k}  {manifest[k]}")
        return

    api_token = load_token()
    with httpx.Client(timeout=60.0) as client:
        jwt = get_upload_token(client, api_token)
        missing = check_missing(client, jwt, hashes)
        print(f"missing on CF: {len(missing)} / {len(hashes)}")
        if missing:
            upload_assets(client, jwt, api_token, files_by_hash, missing)

        print("creating deployment ...")
        dep = create_deployment(client, api_token, manifest, args.branch)
        print(f"deployment id: {dep.get('id')}")
        print(f"url:           {dep.get('url')}")
        env = dep.get("environment")
        print(f"env:           {env}")
        stage = (dep.get("latest_stage") or {}).get("name")
        print(f"stage:         {stage}")


if __name__ == "__main__":
    main()
