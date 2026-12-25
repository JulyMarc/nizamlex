"""VAT Implementing Regulations: rebuilt earlier texts, dates and pages (NZML-098)."""
import json
import re
import sys
import tempfile
import threading
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), *(str(ROOT / "src" / d) for d in ("parse", "pit", "render"))]
import batch_approve  # noqa: E402
import build_vat_ir as ir  # noqa: E402
from apply_official_text import read_texts  # noqa: E402
from pit_viewer import _ordered, load_versions  # noqa: E402
from scripts import review_server as rs  # noqa: E402
from src.pit.signing import canonicalise_body_ar, verify_signature  # noqa: E402
from tests import test_g6_smoke as g6  # noqa: E402

HISTORY = ROOT / "data" / "texts" / "vat-ir-history"


def words(text: str) -> list[str]:
    text = re.sub(r"[\u064b-\u0652\u0640]", "", text).translate(str.maketrans("أإآىةؤئ", "ااايهوي"))
    return re.findall(r"[ء-ي]{2,}", text)


class TestVatIrVersions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.versions = {}
        for v in ir.build()["redactions"]:
            cls.versions.setdefault(v["display_number"], []).append(v)

    def as_of(self, day: str) -> dict[str, str]:
        return {k: v["body_ar"] for k, vs in self.versions.items() for v in vs
                if v["effective_from_gregorian"] <= day <= (v["effective_to_gregorian"] or "9999")}

    def test_periods_are_continuous(self):
        self.assertEqual((len(self.versions), sum(map(len, self.versions.values()))), (82, 161))
        for key, vs in self.versions.items():
            for old, new in zip(vs, vs[1:]):
                with self.subTest(key):
                    self.assertEqual(date.fromisoformat(old["effective_to_gregorian"]) + timedelta(days=1),
                                     date.fromisoformat(new["effective_from_gregorian"]))
                    self.assertNotEqual(words(old["body_ar"]) + re.findall(r"\d+", old["body_ar"]),
                                        words(new["body_ar"]) + re.findall(r"\d+", new["body_ar"]))
            self.assertIsNone(vs[-1]["effective_to_gregorian"])
        self.assertEqual({k for k, vs in self.versions.items() if vs[0]["effective_from_gregorian"] != "2018-01-01"},
                         {"32bis", "36bis", "36bis2"})

    def test_rebuilt_texts_agree_with_real_editions(self):
        for name, day, share in (("gazette-2017.txt", "2018-01-01", 0.98), ("edition-4-june-2020.txt", "2020-07-01", 0.995),
                                 ("edition-6-october-2020.txt", "2020-10-04", 0.995), ("edition-7-october-2021.txt", "2021-11-01", 0.995)):
            printed = " ".join(words((HISTORY / name).read_text(encoding="utf-8")))
            found = total = 0
            for text in self.as_of(day).values():
                w = words(text)
                runs = [" ".join(w[i:i + 4]) for i in range(0, len(w) - 3, 4)]
                total += len(runs)
                found += sum(r in printed for r in runs)
            with self.subTest(name):
                self.assertGreater(found / total, share - 0.03)

    def test_known_changes(self):
        self.assertIn("5,000", self.as_of("2023-06-22")["63"])
        self.assertIn("15,000", self.as_of("2023-06-23")["63"])
        self.assertNotIn("10-", self.as_of("2020-06-30")["79"])
        self.assertIn("10-", self.as_of("2020-07-01")["79"])
        self.assertIn("لقاء مقابل كجزء من نشاطه", self.as_of("2025-04-17")["15"])
        self.assertIn("توريد العقار، سواء كان سكني", self.as_of("2020-10-04")["30"])
        self.assertNotIn("آلية التسجيل الخاص", "".join(self.as_of("2020-10-04").values()))

    def test_first_days_of_2018(self):
        """Umm Al-Qura 4706 of 12 January 2018: two resolutions in force from publication."""
        before, after = self.as_of("2018-01-11"), self.as_of("2018-01-12")
        self.assertEqual({k for k in before if before[k] != after[k]}, {"8", "53", "63", "66"})
        self.assertNotIn("\n8-", before["8"])
        self.assertIn("\n8-", after["8"])
        self.assertIn("لا يقل صافي قيمته", before["63"])
        self.assertNotIn("متى كان ذلك ممكن", before["66"])

    def test_inserted_version_keeps_periods_contiguous(self):
        """Two unsigned versions placed before a signed one: the tool must sign both without a gap (NZML-111)."""
        def record(day, until, event):
            r = {"redaction_id": f"sa-vat-law:prov-901@{day}", "provision_id": "sa-vat-law:prov-901", "display_number": "901",
                 "effective_from_hijri": None, "effective_from_gregorian": day, "effective_to_hijri": None,
                 "effective_to_gregorian": until, "body_ar": canonicalise_body_ar(f"نص {event}"), "body_en": None,
                 "body_en_source": None, "en_delta_summary": "x", "source_amendment_event_ids": [event],
                 "coverage_status": "gap_unreconstructed", "has_transitional_rules": False, "transitional_note": ""}
            return r, {"event_id": event, "instrument_id": "RD-M113-1438", "provision_id": r["provision_id"],
                       "operation": "replace", "amended_scope": "whole", "quoted_amendment_text_ar": "نص",
                       "extraction_method": "manual", "verified": False, "verified_by": None, "verified_at": None}
        first, second = record("2018-01-01", "2018-01-11", "ev-smoke-02"), record("2018-01-12", "2020-06-30", "ev-smoke-03")
        with tempfile.TemporaryDirectory() as tmp:
            pit = g6._mk_fixture(Path(tmp), extra_events=[first[1], second[1]], extra_proposed=[first[0], second[0]])
            staged = pit / "sa-vat-law" / "staging" / "proposed" / "prov-901@2020-07-01.json"
            last = g6._finalise_redaction(json.loads(staged.read_text(encoding="utf-8")), "2027-01-15T10:30:00Z")
            (pit / "sa-vat-law" / "redactions" / "prov-901" / staged.name).write_text(json.dumps(last), encoding="utf-8")
            path = pit / "sa-vat-law" / "amendment_events.json"
            events = json.loads(path.read_text(encoding="utf-8"))
            events["amendment_events"][0].update(verified=True, verified_by="owner", verified_at="2027-01-15T10:25:00Z")
            path.write_text(json.dumps(events), encoding="utf-8")
            cfg = g6._make_cfg(pit)
            state = rs.SessionState(config=cfg)
            rs.startup_reconciliation(cfg, state)
            batch_approve.approve(cfg, state, threading.Lock(), [
                (e, state.staging_by_event[e][2]) for e in ("ev-smoke-02", "ev-smoke-03")], None)
            saved = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((pit / "sa-vat-law/redactions/prov-901").glob("*.json"))]
        self.assertEqual([r["effective_to_gregorian"] for r in saved], ["2018-01-11", "2020-06-30", None])
        self.assertTrue(all(verify_signature(r) for r in saved))

    def test_texts_are_clean(self):
        for name, text in {**read_texts("sa-vat-ir"), **read_texts("sa-vat-ir.earlier")}.items():
            with self.subTest(name):
                self.assertNotRegex(text, r"[\ufb50-\ufdff\ufe70-\ufeff]|  | [،.؛:]|\n\n")
                numbers = [int(n) for n in re.findall(r"^(\d+)-", text, re.M)]
                self.assertEqual(numbers, list(range(1, len(numbers) + 1)))

    def test_site_data_and_order(self):
        site = json.loads((ROOT / "data/extracted/sa-vat-ir.phase2a.json").read_text(encoding="utf-8"))["articles"]
        order = [k for k, _ in _ordered(load_versions(site, "sa-vat-ir"))]
        self.assertEqual(order[31:39], [32, "32bis", 33, 34, 35, 36, "36bis", "36bis2"])


if __name__ == "__main__":
    unittest.main()
