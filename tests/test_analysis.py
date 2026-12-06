import csv
from datetime import date
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import analyze as a
from fetch import flatten


def record(**overrides):
    row = dict(nct_id="NCT00000001", conditions_json='["ALS"]', completion="2020-02-29",
               completion_type="ACTUAL", has_results="1", first_post="2022-02-28",
               first_post_type="ACTUAL", enrollment="50", enrollment_type="ACTUAL")
    return {**row, **overrides}


class Rules(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(a.anniversary(date(2020, 2, 29), 2), date(2022, 2, 28))
        self.assertEqual(a.classify(record()), "by")
        self.assertEqual(a.classify(record(first_post="2022-03-01")), "later")
        self.assertEqual(a.classify(record(first_post="2019-05-01")), "by")
        self.assertEqual(a.classify(record(), 1), "later")

    def test_month_bounds(self):
        r = record(completion="2020-02", first_post="2022-02-15")
        self.assertEqual(a.classify(r), "uncertain")
        self.assertEqual(a.classify({**r, "first_post": "2022-02-01"}), "by")
        self.assertEqual(a.classify({**r, "first_post": "2022-03"}), "later")
        with self.assertRaises(ValueError):
            a.interval("2021")

    def test_unknown_time_and_no_results(self):
        self.assertEqual(a.classify(record(first_post="")), "uncertain")
        self.assertEqual(a.classify(record(first_post_type="ESTIMATED"), actual_only=True), "uncertain")
        self.assertEqual(a.classify(record(has_results="0", first_post="")), "none")
        s = a.summarize([record(), record(first_post=""), record(has_results="0", first_post="")])
        self.assertEqual((s["posted_snapshot"], s["pct_by_lower"], s["pct_by_upper"]), (2, 33.333, 66.667))
        self.assertEqual(a.summarize([])["pct_snapshot"], "")

    def test_scope(self):
        self.assertTrue(a.matches(record(conditions_json='["Familial amyotrophic lateral sclerosis"]'), "full"))
        self.assertFalse(a.matches(record(), "full"))
        self.assertFalse(a.matches(record(conditions_json='["TRIALS"]')))
        self.assertEqual(a.reason(record(completion="")), "completion_missing")
        self.assertEqual(a.reason(record(completion_type="ESTIMATED")), "completion_not_actual")
        self.assertEqual(a.reason(record(completion="2024-01")), "after_period")
        self.assertEqual(a.reason(record(completion="2008-12")), "before_period")
        self.assertEqual(a.size(record()), "50_or_more")
        self.assertEqual(a.size(record(enrollment_type="ESTIMATED")), "unknown_or_not_actual")

    def test_data_guards(self):
        for rows, cutoff in [([record(), record()], date(2025, 1, 1)),
                             ([record(has_results="0")], date(2025, 1, 1)),
                             ([record()], date(2022, 2, 28)),
                             ([record(first_post="2030-01-01")], date(2025, 1, 1))]:
            with self.assertRaises(ValueError):
                a.validate(rows, cutoff)

    def test_projection_is_allowlisted(self):
        study = {"protocolSection": {"identificationModule": {"nctId": "NCT00000001"},
                 "designModule": {"studyType": "INTERVENTIONAL"}, "statusModule": {"overallStatus": "COMPLETED"},
                 "otherModule": {"irrelevant": "omit this"}}, "hasResults": False}
        self.assertNotIn("omit this", str(flatten(study)))
        del study["hasResults"]
        with self.assertRaises(ValueError):
            flatten(study)


class Outputs(unittest.TestCase):
    def table(self, name):
        with (a.ROOT / "results" / name).open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def test_rebuild_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as d, patch.object(a, "OUT", Path(d)):
            a.run()
            for f in Path(d).iterdir():
                self.assertEqual(f.read_bytes(), (a.ROOT / "results" / f.name).read_bytes(), f.name)

    def test_counts_reconcile(self):
        flow = {r["disposition"]: int(r["n"]) for r in self.table("eligibility.csv")}
        src = json.loads((a.ROOT / "data/source.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(flow.values()), src["search_hits"])
        self.assertEqual(len(self.table("classification.csv")), src["search_hits"])
        for name in ["periods.csv", "years.csv", "enrollment.csv", "sensitivity.csv"]:
            rows = self.table(name)
            if name in ("periods.csv", "years.csv"):
                self.assertEqual(sum(int(r["n"]) for r in rows), flow["included"])
            for r in rows:
                posted = sum(int(r[k]) for k in ("by_deadline", "uncertain_timing", "later"))
                self.assertEqual(posted, int(r["posted_snapshot"]))
                self.assertEqual(posted + int(r["no_results"]), int(r["n"]))
        for p in self.table("periods.csv"):
            for name in ["years.csv", "enrollment.csv"]:
                sub = [r for r in self.table(name) if
                       (p["first_year"] <= r["year"] <= p["last_year"] if name == "years.csv" else
                        (r["first_year"], r["last_year"]) == (p["first_year"], p["last_year"]))]
                for k in ("n", "posted_snapshot", "by_deadline", "uncertain_timing"):
                    self.assertEqual(sum(int(r[k]) for r in sub), int(p[k]))

    def test_figure(self):
        root = ElementTree.parse(a.ROOT / "results/availability.svg").getroot()
        self.assertEqual(root.get("role"), "img")
        self.assertTrue(root.find("{http://www.w3.org/2000/svg}desc").text)

    def test_manifest(self):
        lines = (a.ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
        for line in lines:
            digest, path = line.split("  ", 1)
            self.assertEqual(digest, hashlib.sha256((a.ROOT / path).read_bytes()).hexdigest(), path)


if __name__ == "__main__":
    unittest.main()
