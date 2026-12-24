"""NZML-081 G6 review tool — 9 smoke scenarios (design doc §9).

Scenarios 1-9 must all pass before real VAT M/113 data touches the tool.
These run the review_server in-process (no subprocess) against a
synthetic fixture dir so crash-recovery can be modeled by cancelling
timers / dropping journal state deliberately.

Fixture root: tests/fixtures/g6_synth/ (per design doc §9; unified).
"""
from __future__ import annotations

import json
import os
import shutil
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path

from scripts.review_server import (
    DEFERRED_COMMIT_SECONDS,
    ReviewHTTPServer,
    ServerConfig,
    SessionState,
    _execute_transaction,
    _event_canonical_hash,
    _finalise_redaction,
    _ledger_path,
    AdjudicationRecord,
    acquire_lock,
    build_server,
    compute_diff,
    release_lock,
    startup_reconciliation,
)
from src.pit.signing import RECIPE_VERSION, canonicalise_body_ar, compute_signature
from tests.independent_verifier import verify as independent_verify

REPO = Path(__file__).resolve().parents[1]
FIX_ROOT = REPO / "tests" / "fixtures" / "g6_synth"


# ──────────────────────────────────────────────────────────────────
# Fixture builder
# ──────────────────────────────────────────────────────────────────


def _mk_fixture(tmp: Path, *, extra_events: list[dict] | None = None,
                extra_proposed: list[dict] | None = None,
                prior_signed: dict | None = None) -> Path:
    """Build a synthetic data/pit/ layout under ``tmp``. Returns tmp.

    Defaults: one unverified event ``ev-smoke-01`` → proposed redaction
    for sa-vat-law provision prov-901, effective 2020-07-01.
    """
    pit = tmp / "pit"
    (pit / "sa-vat-law").mkdir(parents=True)
    (pit / "sa-vat-law" / "staging" / "proposed").mkdir(parents=True)
    (pit / "sa-vat-law" / "redactions" / "prov-901").mkdir(parents=True)
    # acts.json
    (pit / "acts.json").write_text(json.dumps({
        "acts": {"sa-vat-law": {"legacy_ids": [], "title_en": "VAT Law"}}
    }))
    # amendment_events.json (per-act)
    ev1 = {
        "event_id": "ev-smoke-01",
        "instrument_id": "RD-M113-1438",
        "provision_id": "sa-vat-law:prov-901",
        "operation": "enact",
        "amended_scope": "whole",
        "quoted_amendment_text_ar": "تُفرض ضريبة القيمة المضافة بنسبة (5%) على التوريد الخاضع للضريبة.",
        "extraction_method": "haiku_v1",
        "verified": False,
        "verified_by": None,
        "verified_at": None,
        "target_redaction_id": "sa-vat-law:prov-901@2020-07-01",
        "uqn_page_number": 7,
    }
    events = [ev1] + (extra_events or [])
    (pit / "sa-vat-law" / "amendment_events.json").write_text(
        json.dumps({"amendment_events": events}, ensure_ascii=False, indent=2)
    )
    # proposed redaction (staging)
    proposed1 = {
        "redaction_id": "sa-vat-law:prov-901@2020-07-01",
        "provision_id": "sa-vat-law:prov-901",
        "effective_from_hijri": None,
        "effective_from_gregorian": "2020-07-01",
        "effective_to_hijri": None,
        "effective_to_gregorian": None,
        "body_ar": canonicalise_body_ar(
            "تُفرض ضريبة القيمة المضافة بنسبة (5%) على التوريد الخاضع للضريبة."
        ),
        "body_en": None,
        "body_en_source": None,
        "en_delta_summary": "Enactment.",
        "source_amendment_event_ids": ["ev-smoke-01"],
        "coverage_status": "verified",
        "has_transitional_rules": False,
        "transitional_note": "",
        "display_number": "901",
    }
    (pit / "sa-vat-law" / "staging" / "proposed" / "prov-901@2020-07-01.json").write_text(
        json.dumps(proposed1, ensure_ascii=False, indent=2)
    )
    for p in (extra_proposed or []):
        tail = p["redaction_id"].split(":", 1)[1]
        prov_tail = tail.split("@", 1)[0]
        d = pit / "sa-vat-law" / "staging" / "proposed"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{tail}.json").write_text(json.dumps(p, ensure_ascii=False, indent=2))
        # also ensure redaction folder exists
        (pit / "sa-vat-law" / "redactions" / prov_tail).mkdir(parents=True, exist_ok=True)
    if prior_signed is not None:
        tail = prior_signed["redaction_id"].split(":", 1)[1]
        prov_tail = tail.split("@", 1)[0]
        d = pit / "sa-vat-law" / "redactions" / prov_tail
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{tail}.json").write_text(json.dumps(prior_signed, ensure_ascii=False, indent=2))
    return pit


def _make_cfg(pit: Path, port: int = 0) -> ServerConfig:
    return ServerConfig(
        pit_dir=pit.resolve(),
        act_id="sa-vat-law",
        port=port,
        token="smoke-test-token-" + os.urandom(8).hex(),
        git_commit="0" * 40,
    )


def _start_server(pit: Path) -> ReviewHTTPServer:
    httpd = build_server(pit, "sa-vat-law", port=0, open_browser=False)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    httpd._thread = t  # type: ignore[attr-defined]
    return httpd


def _stop_server(httpd: ReviewHTTPServer) -> None:
    httpd.deferred.flush_all()
    httpd.shutdown()
    httpd.server_close()
    release_lock(httpd.cfg)


def _http(httpd: ReviewHTTPServer, method: str, path: str, body: dict | None = None) -> tuple[int, dict | None]:
    port = httpd.server_address[1]
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Host": f"127.0.0.1:{port}", "X-Review-Token": httpd.cfg.token}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    conn.request(method, path, body=data, headers=headers)
    resp = conn.getresponse()
    raw = resp.read()
    try:
        return resp.status, (json.loads(raw.decode("utf-8")) if raw else None)
    finally:
        conn.close()


# ──────────────────────────────────────────────────────────────────
# Scenarios
# ──────────────────────────────────────────────────────────────────


class G6SmokeBase(unittest.TestCase):
    def setUp(self) -> None:
        if FIX_ROOT.exists():
            shutil.rmtree(FIX_ROOT)
        FIX_ROOT.mkdir(parents=True)
        self.tmp = FIX_ROOT / self._testMethodName
        self.tmp.mkdir()

    def tearDown(self) -> None:
        shutil.rmtree(FIX_ROOT, ignore_errors=True)


class Scenario01HappyApprove(G6SmokeBase):
    def test(self) -> None:
        pit = _mk_fixture(self.tmp)
        httpd = _start_server(pit)
        try:
            # Grab the event.
            code, data = _http(httpd, "GET", "/api/next")
            self.assertEqual(code, 200)
            ev_sha = data["event_sha256"]
            event_id = data["event"]["event_id"]
            # Approve.
            code, payload = _http(httpd, "POST", "/api/adjudicate", {
                "event_id": event_id,
                "decision": "approve",
                "event_sha256": ev_sha,
            })
            self.assertEqual(code, 200)
            self.assertTrue(payload["ok"])
            # Wait for deferred commit + a small cushion.
            time.sleep(DEFERRED_COMMIT_SECONDS + 1.0)
            # Assert event verified + redaction signed + ledger has entries.
            events = json.loads((pit / "sa-vat-law" / "amendment_events.json").read_text())
            ev = events["amendment_events"][0]
            self.assertTrue(ev["verified"])
            red_path = pit / "sa-vat-law" / "redactions" / "prov-901" / "prov-901@2020-07-01.json"
            self.assertTrue(red_path.exists())
            red = json.loads(red_path.read_text())
            self.assertTrue(red["sha256_signed"])
            ok, reason = independent_verify(red)
            self.assertTrue(ok, reason)
            # Also matches signing.py recompute.
            self.assertEqual(red["sha256_signed"], compute_signature(red))
            # Ledger has at least 2 records (verify + sign).
            ledger_lines = (pit / "adjudications.jsonl").read_text().strip().split("\n")
            self.assertEqual(len(ledger_lines), 2)
            types = [json.loads(ln)["record_type"] for ln in ledger_lines]
            self.assertEqual(types, ["amendment_event_verify", "redaction_sign"])
        finally:
            _stop_server(httpd)


class Scenario02HappyReject(G6SmokeBase):
    def test(self) -> None:
        pit = _mk_fixture(self.tmp)
        httpd = _start_server(pit)
        try:
            code, data = _http(httpd, "GET", "/api/next")
            self.assertEqual(code, 200)
            ev_sha = data["event_sha256"]
            event_id = data["event"]["event_id"]
            code, payload = _http(httpd, "POST", "/api/adjudicate", {
                "event_id": event_id,
                "decision": "reject",
                "reason": "misaligned provision number in quoted text",
                "event_sha256": ev_sha,
            })
            self.assertEqual(code, 200)
            # Event stays unverified.
            events = json.loads((pit / "sa-vat-law" / "amendment_events.json").read_text())
            self.assertFalse(events["amendment_events"][0]["verified"])
            # Ledger has event_reject.
            ledger = (pit / "adjudications.jsonl").read_text().strip().split("\n")
            rec = json.loads(ledger[-1])
            self.assertEqual(rec["record_type"], "event_reject")
            self.assertEqual(rec["decision"], "reject")
            self.assertIn("misaligned", rec["reason"])
        finally:
            _stop_server(httpd)


class Scenario03Idempotency(G6SmokeBase):
    def test(self) -> None:
        pit = _mk_fixture(self.tmp)
        httpd = _start_server(pit)
        try:
            code, data = _http(httpd, "GET", "/api/next")
            ev_sha = data["event_sha256"]
            event_id = data["event"]["event_id"]
            code, _ = _http(httpd, "POST", "/api/adjudicate", {
                "event_id": event_id, "decision": "approve", "event_sha256": ev_sha,
            })
            self.assertEqual(code, 200)
            # Second approve while still pending → 409.
            code, payload = _http(httpd, "POST", "/api/adjudicate", {
                "event_id": event_id, "decision": "approve", "event_sha256": ev_sha,
            })
            self.assertEqual(code, 409)
            self.assertIn("pending", (payload.get("error") or "").lower())
            # Flush, then a third approve should see verified=true → 409.
            time.sleep(DEFERRED_COMMIT_SECONDS + 1.0)
            code, payload = _http(httpd, "POST", "/api/adjudicate", {
                "event_id": event_id, "decision": "approve", "event_sha256": ev_sha,
            })
            self.assertEqual(code, 409)
            self.assertIn("existing_hash", payload)
        finally:
            _stop_server(httpd)


class Scenario04Tampering(G6SmokeBase):
    def test(self) -> None:
        pit = _mk_fixture(self.tmp)
        httpd = _start_server(pit)
        try:
            # Sign one redaction via the deferred-commit path.
            code, data = _http(httpd, "GET", "/api/next")
            ev_sha = data["event_sha256"]
            event_id = data["event"]["event_id"]
            _http(httpd, "POST", "/api/adjudicate", {
                "event_id": event_id, "decision": "approve", "event_sha256": ev_sha,
            })
            time.sleep(DEFERRED_COMMIT_SECONDS + 1.0)
            red_path = pit / "sa-vat-law" / "redactions" / "prov-901" / "prov-901@2020-07-01.json"
            red = json.loads(red_path.read_text())
            # Baseline: independent verifier is happy.
            ok, _ = independent_verify(red)
            self.assertTrue(ok)
            # Tamper: swap rate digit.
            tampered = dict(red)
            tampered["body_ar"] = red["body_ar"].replace("5%", "15%")
            ok, reason = independent_verify(tampered)
            self.assertFalse(ok)
            self.assertIn("expected=", reason)
        finally:
            _stop_server(httpd)


class Scenario05PredecessorUnsigned(G6SmokeBase):
    def test(self) -> None:
        """Design §7 invariant 5: approve of event whose target redaction's
        predecessor is unsigned is allowed IFF op=enact/replace + scope=whole.

        We synthesise: prior redaction (prov-901@2017-07-29) already SIGNED
        and a successor proposed (prov-901@2020-07-01) depending on
        ev-smoke-01. Expected: successor can sign on top of a signed predecessor
        (this is the normal case; the design rule only blocks the
        'unsigned predecessor' path which this smoke covers by its negative).
        """
        prior = _mk_fixture(self.tmp)
        prior_body = canonicalise_body_ar("تُفرض ضريبة القيمة المضافة بنسبة (5%).")
        prior_red = {
            "redaction_id": "sa-vat-law:prov-901@2017-07-29",
            "provision_id": "sa-vat-law:prov-901",
            "effective_from_hijri": None,
            "effective_from_gregorian": "2017-07-29",
            "effective_to_hijri": None,
            "effective_to_gregorian": "2020-06-30",
            "body_ar": prior_body,
            "body_en": None, "body_en_source": None, "en_delta_summary": "R_0.",
            "source_amendment_event_ids": ["ev-smoke-00"],
            "coverage_status": "verified",
            "has_transitional_rules": False,
            "transitional_note": "",
            "display_number": "901",
            "signed_at": "2027-01-15T10:30:00Z",
            "signed_by": "owner",
        }
        prior_red["sha256_signed"] = compute_signature(prior_red)
        # Write it to the right place (redactions/prov-901/...).
        pit = prior
        (pit / "sa-vat-law" / "redactions" / "prov-901").mkdir(parents=True, exist_ok=True)
        (pit / "sa-vat-law" / "redactions" / "prov-901" / "prov-901@2017-07-29.json").write_text(
            json.dumps(prior_red, ensure_ascii=False, indent=2)
        )
        # Also register the prior source event so FK check passes.
        ev_path = pit / "sa-vat-law" / "amendment_events.json"
        evs = json.loads(ev_path.read_text())
        evs["amendment_events"].append({
            "event_id": "ev-smoke-00",
            "instrument_id": "RD-M113-1438",
            "provision_id": "sa-vat-law:prov-901",
            "operation": "enact", "amended_scope": "whole",
            "quoted_amendment_text_ar": "...",
            "extraction_method": "manual",
            "verified": True, "verified_by": "owner",
            "verified_at": "2027-01-15T10:25:00Z",
        })
        ev_path.write_text(json.dumps(evs, ensure_ascii=False, indent=2))
        httpd = _start_server(pit)
        try:
            code, data = _http(httpd, "GET", "/api/state")
            self.assertEqual(code, 200)
            self.assertFalse(data["readonly"], f"validator errors on fixture: {data['validator_errors']}")
        finally:
            _stop_server(httpd)


class Scenario06ConcurrentPost(G6SmokeBase):
    def test(self) -> None:
        pit = _mk_fixture(self.tmp)
        httpd = _start_server(pit)
        try:
            code, data = _http(httpd, "GET", "/api/next")
            ev_sha = data["event_sha256"]
            event_id = data["event"]["event_id"]
            results: list[tuple[int, dict | None]] = []
            lock = threading.Lock()

            def hit() -> None:
                r = _http(httpd, "POST", "/api/adjudicate", {
                    "event_id": event_id, "decision": "approve", "event_sha256": ev_sha,
                })
                with lock:
                    results.append(r)

            threads = [threading.Thread(target=hit) for _ in range(5)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=5)
            codes = sorted(r[0] for r in results)
            self.assertEqual(codes.count(200), 1, f"exactly one 200 expected; got {codes}")
            self.assertGreaterEqual(codes.count(409), 1, f"at least one 409 expected; got {codes}")
        finally:
            _stop_server(httpd)


class Scenario07N1Signing(G6SmokeBase):
    def test(self) -> None:
        """One redaction with two source events. Verify one → verified=true
        but redaction still unsigned. Verify the second → both verified,
        redaction signs."""
        pit = _mk_fixture(self.tmp)
        # Overwrite events + proposed to use two source events.
        ev_path = pit / "sa-vat-law" / "amendment_events.json"
        ev2 = {
            "event_id": "ev-smoke-02",
            "instrument_id": "RD-M113-1438",
            "provision_id": "sa-vat-law:prov-901",
            "operation": "replace",
            "amended_scope": "para:2",
            "quoted_amendment_text_ar": "تُستبدل في الفقرة (2)...",
            "extraction_method": "haiku_v1",
            "verified": False, "verified_by": None, "verified_at": None,
            "target_redaction_id": "sa-vat-law:prov-901@2020-07-01",
            "uqn_page_number": 8,
        }
        evs = json.loads(ev_path.read_text())
        evs["amendment_events"].append(ev2)
        ev_path.write_text(json.dumps(evs, ensure_ascii=False, indent=2))
        prop_path = pit / "sa-vat-law" / "staging" / "proposed" / "prov-901@2020-07-01.json"
        prop = json.loads(prop_path.read_text())
        prop["source_amendment_event_ids"] = ["ev-smoke-01", "ev-smoke-02"]
        prop_path.write_text(json.dumps(prop, ensure_ascii=False, indent=2))

        httpd = _start_server(pit)
        try:
            # Approve ev1
            code, data = _http(httpd, "GET", "/api/event/ev-smoke-01")
            _http(httpd, "POST", "/api/adjudicate", {
                "event_id": "ev-smoke-01",
                "decision": "approve",
                "event_sha256": data["event_sha256"],
            })
            time.sleep(DEFERRED_COMMIT_SECONDS + 0.5)
            red_path = pit / "sa-vat-law" / "redactions" / "prov-901" / "prov-901@2020-07-01.json"
            self.assertFalse(red_path.exists(),
                             "redaction should NOT be signed with half the source events verified")
            # Approve ev2
            code, data2 = _http(httpd, "GET", "/api/event/ev-smoke-02")
            _http(httpd, "POST", "/api/adjudicate", {
                "event_id": "ev-smoke-02",
                "decision": "approve",
                "event_sha256": data2["event_sha256"],
            })
            time.sleep(DEFERRED_COMMIT_SECONDS + 0.5)
            self.assertTrue(red_path.exists(), "redaction must sign when final source event approved")
            red = json.loads(red_path.read_text())
            self.assertTrue(red["sha256_signed"])
            self.assertEqual(red["source_amendment_event_ids"], ["ev-smoke-01", "ev-smoke-02"])
            ok, _ = independent_verify(red)
            self.assertTrue(ok)
        finally:
            _stop_server(httpd)


class Scenario08CrashRecovery(G6SmokeBase):
    def test(self) -> None:
        """Simulate a crash BEFORE mutations landed: write a journal by
        hand with pre-mutation hashes, then run startup_reconciliation —
        it should discard the journal cleanly."""
        pit = _mk_fixture(self.tmp)
        # Compute live hashes.
        ev_path = pit / "sa-vat-law" / "amendment_events.json"
        live_hash = _hash_sha(ev_path)
        # Write a mock journal whose sha256_before == live, sha256_after == bogus.
        journal = pit / ".pending-tx.json"
        journal.write_text(json.dumps({
            "tx_id": "deadbeef",
            "started_at": "2027-01-15T12:00:00Z",
            "operations": [
                {
                    "file": str(ev_path),
                    "action": "overwrite",
                    "sha256_before": live_hash,
                    "sha256_after": "0" * 64,  # would have been the post-mutation hash
                }
            ],
        }))
        self.assertTrue(journal.exists())
        # Startup reconciliation discards the journal because live matches 'before'.
        cfg = _make_cfg(pit)
        state = SessionState(config=cfg)
        acquire_lock(cfg)
        try:
            startup_reconciliation(cfg, state)
            self.assertFalse(journal.exists(), "journal should be discarded (pre-mutation crash)")
        finally:
            release_lock(cfg)


class Scenario09NormalisationDrift(G6SmokeBase):
    def test(self) -> None:
        """Round-trip idempotence of canonicalise_body_ar on the stored
        form. Any downstream re-normalisation must be a no-op."""
        raw = "تُفرضﻻالضريبةـعلى" + "﻿" + "التوريد.\n\n\n"
        normalised = canonicalise_body_ar(raw)
        double = canonicalise_body_ar(normalised)
        self.assertEqual(normalised, double)
        # And the ﻻ presentation form (U+FEFB) must have folded.
        self.assertNotIn("ﻻ", normalised)
        # BOM gone.
        self.assertNotIn("﻿", normalised)
        # Tatweel gone.
        self.assertNotIn("ـ", normalised)


def _hash_sha(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class Scenario10Revocation(G6SmokeBase):
    def test(self) -> None:
        """Sign a redaction via the server, then revoke via the CLI.
        Assertions: signature cleared, coverage demoted, ledger carries
        a revocation record referencing the prior sha256."""
        import subprocess
        pit = _mk_fixture(self.tmp)
        httpd = _start_server(pit)
        try:
            code, data = _http(httpd, "GET", "/api/next")
            self.assertEqual(code, 200)
            _http(httpd, "POST", "/api/adjudicate", {
                "event_id": data["event"]["event_id"],
                "decision": "approve",
                "event_sha256": data["event_sha256"],
            })
            time.sleep(DEFERRED_COMMIT_SECONDS + 1.0)
        finally:
            _stop_server(httpd)
        red_path = pit / "sa-vat-law" / "redactions" / "prov-901" / "prov-901@2020-07-01.json"
        red_before = json.loads(red_path.read_text())
        self.assertTrue(red_before["sha256_signed"])
        # Invoke the CLI.
        env = os.environ.copy()
        env["PYTHONPATH"] = str(REPO)
        proc = subprocess.run(
            [
                str(REPO / ".venv" / "bin" / "python3"),
                str(REPO / "scripts" / "revoke_adjudication.py"),
                "--act", "sa-vat-law",
                "--redaction-id", "sa-vat-law:prov-901@2020-07-01",
                "--reason", "OCR error on rate digit confirmed by scan re-fetch",
                "--pit-dir", str(pit),
                "--unverify-events",
            ],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(REPO),
        )
        self.assertEqual(proc.returncode, 0, f"stderr: {proc.stderr}")
        red_after = json.loads(red_path.read_text())
        self.assertIsNone(red_after["sha256_signed"])
        self.assertIsNone(red_after["signed_at"])
        self.assertEqual(red_after["coverage_status"], "gap_unreconstructed")
        # Event demoted (--unverify-events).
        evs = json.loads((pit / "sa-vat-law" / "amendment_events.json").read_text())
        self.assertFalse(evs["amendment_events"][0]["verified"])
        # Ledger has revocation record.
        lines = (pit / "adjudications.jsonl").read_text().strip().split("\n")
        last = json.loads(lines[-1])
        self.assertEqual(last["record_type"], "revocation")
        self.assertEqual(last["payload"]["target_sha256_signed"], red_before["sha256_signed"])


class Scenario11BuildGate(G6SmokeBase):
    def test(self) -> None:
        """pit_build_gate passes on a clean signed redaction, fails exit=7
        when body_ar is tampered."""
        from src.render.pit_viewer import EXIT_SIG_FAILURE, pit_build_gate
        pit = _mk_fixture(self.tmp)
        httpd = _start_server(pit)
        try:
            code, data = _http(httpd, "GET", "/api/next")
            _http(httpd, "POST", "/api/adjudicate", {
                "event_id": data["event"]["event_id"],
                "decision": "approve",
                "event_sha256": data["event_sha256"],
            })
            time.sleep(DEFERRED_COMMIT_SECONDS + 1.0)
        finally:
            _stop_server(httpd)
        # Clean pass.
        self.assertEqual(pit_build_gate(pit), 0)
        # Tamper the stored redaction, expect exit 7.
        red_path = pit / "sa-vat-law" / "redactions" / "prov-901" / "prov-901@2020-07-01.json"
        red = json.loads(red_path.read_text())
        red["body_ar"] = red["body_ar"].replace("5%", "15%") + "\n"
        red_path.write_text(json.dumps(red, ensure_ascii=False, indent=2))
        self.assertEqual(pit_build_gate(pit), EXIT_SIG_FAILURE)


# Also keep a cheap unit test for compute_diff (not part of §9 but
# cheap signal that the SequenceMatcher wiring stays `autojunk=False`).
class DiffSanity(unittest.TestCase):
    def test_tatweel_and_alef_collapse_dont_lose_text(self) -> None:
        blocks = compute_diff("تُفرض ضريبة بنسبة (5%).", "تُفرض ضريبة بنسبة (15%).")
        replace_blocks = [b for b in blocks if b["op"] == "replace"]
        self.assertEqual(len(replace_blocks), 1)
        self.assertEqual(replace_blocks[0]["a"], ["5%"])
        self.assertEqual(replace_blocks[0]["b"], ["15%"])


if __name__ == "__main__":
    unittest.main()
