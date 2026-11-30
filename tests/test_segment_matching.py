"""Inspection selection and aggregation on small in-memory road records."""

import importlib.util
import unittest
from unittest.mock import patch


@unittest.skipUnless(importlib.util.find_spec("pandas") is not None, "pandas is needed for inspection records")
class SegmentMatchingTests(unittest.TestCase):
    def setUp(self):
        import pandas as pd
        import Match_Segments_And_Performance_Metrics as matching
        self.pd = pd
        self.matching = matching

    def row(self, route, start, end, pci, damage):
        values = {
            "Route Number": route, "Starting Milepost": start, "Ending Milepost": end,
            "Evaluation Grade": "Good", "PCI": pci, "Total Damaged Area": damage,
        }
        for name in ["Damage Rate (DR)", "IRI", "RQI", "RD", "RDI", "WR", "PWI", "PB", "PBI", "PQI"]:
            values[name] = 90
        for name in [
            "Converted Damaged Area", "Minor Alligator Cracking", "Moderate Alligator Cracking", "Severe Alligator Cracking",
            "Minor Block Cracking", "Severe Block Cracking", "Minor Longitudinal Cracking", "Severe Longitudinal Cracking",
            "Minor Transverse Cracking", "Severe Transverse Cracking", "Minor Potholes", "Severe Potholes",
            "Minor Loose Material", "Severe Loose Material", "Minor Settlement", "Severe Settlement",
            "Minor Rutting", "Severe Rutting", "Minor Waviness/Bulging", "Severe Waviness/Bulging",
            "Seepage Oil", "Patch", "Block Patch", "Strip Patch",
        ]:
            values[name] = 0
        return values

    def match(self, rows, route="G001", start=10, end=20):
        with patch.object(self.matching.pd, "read_excel", return_value=self.pd.DataFrame(rows)):
            return self.matching.MatchSegmentsAndPerformanceMetrics("inspections.xlsx", route, start, end)

    def test_partial_overlaps_are_included_and_other_routes_are_excluded(self):
        rows, summary = self.match([
            self.row("G001", 5, 12, 88, 2), self.row("G001", 18, 25, 74, 3),
            self.row("G002", 10, 20, 50, 100), self.row("G001", 30, 40, 60, 100),
        ])
        self.assertEqual([row["Starting Milepost"] for row in rows], [5, 18])
        self.assertEqual(summary["PCI"], 74)
        self.assertEqual(summary["Total Damaged Area"], 5)

    def test_nearest_fallback_stays_on_the_requested_route(self):
        rows, summary = self.match([
            self.row("G001", 30, 40, 77, 4), self.row("G001", 50, 60, 80, 6),
            self.row("G002", 10, 20, 99, 1),
        ])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Starting Milepost"], 30)
        self.assertEqual(summary["PCI"], 77)

    def test_missing_route_is_reported_before_aggregation(self):
        with self.assertRaisesRegex(ValueError, "No inspection records.*G001"):
            self.match([self.row("G002", 10, 20, 99, 1)])

    def test_missing_mileposts_are_reported_before_nearest_selection(self):
        with self.assertRaisesRegex(ValueError, "No valid inspection mileposts.*G001"):
            self.match([self.row("G001", float("nan"), float("nan"), 99, 1)])


if __name__ == "__main__":
    unittest.main()
