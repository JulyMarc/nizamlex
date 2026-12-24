#!/usr/bin/env python3
"""NZML-085b: check the signing recipe on the real VAT Law versions before the owner signs.

1. All 55 texts: stored in canonical form, stable on a second pass, same result in
   the independent verifier, no unexpected characters.
2. All 55: same hash from signing.py, tests/independent_verifier.py and Node (RFC 8785).
3. Rehearsal in a temporary copy with the real tools: the batch, then Article 2 over
   HTTP; then validator, build gate, and a one-letter change that must be caught.
data/pit itself is only read.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from collections import Counter
from http.client import HTTPConnection
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "tests"), str(ROOT / "src" / "render")]
import batch_approve  # noqa: E402
import independent_verifier as other  # noqa: E402
import review_server as rs  # noqa: E402
from pit_viewer import pit_build_gate  # noqa: E402
from src.pit.signing import canonicalise_body_ar, compute_signature, scan_for_joiners  # noqa: E402

PIT = ROOT / "data" / "pit"
ALLOWED = re.compile(r"[ء-ي\u064b-\u0652\d\n .,،؛:()/%\-]")
failures: list[str] = []


def check(ok: bool, name: str) -> None:
    print(("ok    " if ok else "FAIL  ") + name)
    if not ok:
        failures.append(name)


def tree_hash(folder: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(x for x in folder.rglob("*") if x.is_file()):
        h.update(str(p.relative_to(folder)).encode() + p.read_bytes())
    return h.hexdigest()


def node_hashes(paths: list[Path]) -> dict[str, str]:
    out = subprocess.run(["node", str(ROOT / "tests" / "jcs_verify.mjs"), *map(str, paths)],
                         capture_output=True, text=True, check=True).stdout
    return dict(line.split(" ") for line in out.splitlines())


def http(httpd, method: str, path: str, body: dict | None = None) -> dict:
    port = httpd.server_address[1]
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request(method, path, json.dumps(body) if body else None, {
        "Host": f"127.0.0.1:{port}", "X-Review-Token": httpd.cfg.token, "Content-Type": "application/json"})
    data = json.loads(conn.getresponse().read())
    conn.close()
    return data


def main() -> int:
    before = tree_hash(PIT)
    staged = [json.loads(p.read_text(encoding="utf-8")) for d in ("proposed", "held")
              for p in sorted((PIT / "sa-vat-law" / "staging" / d).glob("prov-*.json"))]
    bodies = [r["body_ar"] for r in staged]
    check(len(staged) == 55, "55 versions present")
    check(all(canonicalise_body_ar(b) == b for b in bodies), "texts are in canonical form")
    check(all(canonicalise_body_ar(canonicalise_body_ar(b)) == canonicalise_body_ar(b) for b in bodies),
          "second pass changes nothing")
    check(all(other._canon_ar(b) == b for b in bodies), "independent verifier gives the same text")
    odd = Counter(c for b in bodies for c in b if not ALLOWED.match(c))
    print("      other characters:", {f"U+{ord(c):04X} {unicodedata.name(c, '?')}": n for c, n in odd.items()} or "none")
    check(not any(scan_for_joiners(b) for b in bodies), "no invisible joiners")
    check(all(r["sha256_signed"] is None for r in staged), "nothing is signed yet")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        rs.LOG_PATH = tmp / "review.log"
        final = [rs._finalise_redaction(r, "2026-12-24T00:00:00Z") for r in staged]
        paths = []
        for i, r in enumerate(final):
            paths.append(tmp / f"{i}.json")
            paths[-1].write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        node = node_hashes(paths)
        check(all(r["sha256_signed"] == compute_signature(r) == other.independent_signature(r)
                  == node[r["redaction_id"]] for r in final), "three implementations agree on 55 hashes")
        check(len(set(node.values())) == 55, "55 different hashes")

        pit = tmp / "pit"
        shutil.copytree(PIT, pit)
        cli = [sys.executable, "-c",
               "import sys; from pathlib import Path; sys.path[:0]=sys.argv[1:3]; import batch_approve as b;"
               "b.rs.LOG_PATH=Path(sys.argv[3]); sys.argv=['batch_approve','--pit-dir',*sys.argv[4:]]; sys.exit(b.main())",
               str(ROOT), str(ROOT / "scripts"), str(tmp / "review.log"), str(pit)]
        dry = subprocess.run(cli, capture_output=True, text=True)
        code = re.search(r"--confirm (\w+)", dry.stdout)
        check(bool(code) and not (pit / "adjudications.jsonl").exists(), "batch without a code signs nothing")
        wrong = subprocess.run([*cli, "--confirm", "0" * 12], capture_output=True, text=True)
        check(wrong.returncode != 0 and not (pit / "adjudications.jsonl").exists(), "batch refuses a wrong code")
        run = subprocess.run([*cli, "--confirm", code[1] if code else ""], capture_output=True, text=True)
        check("signed 51 articles" in run.stdout, f"batch signs 51 articles {run.stderr.splitlines()[-1:] if run.returncode else ''}")

        httpd = rs.build_server(pit, "sa-vat-law", port=0, open_browser=False)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()

        def approve(payload: dict) -> None:
            answer = http(httpd, "POST", "/api/adjudicate", {
                "event_id": payload["event"]["event_id"], "decision": "approve",
                "event_sha256": payload["event_sha256"],
                "proposed_redaction_sha256": payload["proposed_redaction_sha256"]})
            if not answer.get("ok"):
                failures.append(f"approve: {answer}")
            time.sleep(rs.DEFERRED_COMMIT_SECONDS + 0.7)

        first = http(httpd, "GET", "/api/next")
        check(first["event"]["event_id"] == "ev-00002", "review page starts with the old Article 2")
        approve(http(httpd, "GET", "/api/event/ev-00054"))
        state = http(httpd, "GET", "/api/state")
        check(state["counts"]["failed"] == 1 and state["counts"]["approved"] == 0,
              "new Article 2 cannot be signed before the old one")
        approve(first)
        second = http(httpd, "GET", "/api/next")
        check(second["event"]["event_id"] == "ev-00054" and any(b["op"] != "equal" for b in second["diff_blocks"]),
              "then shows the new Article 2 with a diff")
        approve(second)
        check(http(httpd, "GET", "/api/next").get("done") is True, "queue is empty; Article 49 was not offered")
        httpd.shutdown()
        httpd.server_close()
        rs.release_lock(httpd.cfg)

        cfg = rs.ServerConfig(pit_dir=pit, act_id="sa-vat-law", port=0, token="", git_commit="0" * 40)
        check(not rs._run_validator(cfg)[0], "validator is clean after signing")
        signed_paths = sorted((pit / "sa-vat-law" / "redactions").rglob("*.json"))
        signed = [json.loads(p.read_text(encoding="utf-8")) for p in signed_paths]
        node = node_hashes(signed_paths)
        check(len(signed) == 53 and all(other.verify(r)[0] and node[r["redaction_id"]] == r["sha256_signed"]
                                        for r in signed), "53 signed files verify in both other implementations")
        source = {r["redaction_id"]: r for r in staged}
        check(all(r["body_ar"] == source[r["redaction_id"]]["body_ar"] for r in signed), "signing did not change any text")
        ledger = [json.loads(x) for x in (pit / "adjudications.jsonl").read_text().splitlines()]
        check(Counter(x["record_type"] for x in ledger) == {"amendment_event_verify": 53, "redaction_sign": 53}
              and sum("batch" in x["payload"] for x in ledger) == 51, "ledger: 53 approvals, 51 marked as batch")
        check(pit_build_gate(pit) == 0, "build gate accepts the result")
        target = signed_paths[0]
        target.write_text(target.read_text(encoding="utf-8").replace("ال", "لا", 1), encoding="utf-8")
        check(pit_build_gate(pit) == 7, "build gate catches one changed letter")

    check(tree_hash(PIT) == before, "data/pit unchanged")
    print(f"\npresign gate: {'FAIL ' + str(failures) if failures else 'CLEAR'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
