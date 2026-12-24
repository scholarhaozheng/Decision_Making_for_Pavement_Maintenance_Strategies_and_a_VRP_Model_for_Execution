"""Condition parsing without running the file-based mission pipeline."""

import ast
from pathlib import Path
import re
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "processing_mission_data.py"
tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                and node.name == "parse_condi_discribe")
namespace = {"re": re}
exec(compile(ast.Module(body=[function], type_ignores=[]), str(SOURCE), "exec"), namespace)
parse = namespace["parse_condi_discribe"]


class ConditionParserTests(unittest.TestCase):
    def test_left_then_right_do_not_share_distress(self):
        self.assertEqual(parse(condi_discribe="left side: mild rutting; right side: severe potholes"),
                         {"left": [("mild", "rutting")], "right": [("severe", "potholes")]})

    def test_right_then_left_do_not_share_distress(self):
        self.assertEqual(parse(condi_discribe="right side: mild rutting; left side: severe potholes"),
                         {"right": [("mild", "rutting")], "left": [("severe", "potholes")]})

    def test_case_used_in_supplied_mission_csv(self):
        self.assertEqual(parse(condi_discribe="Right side: mild rutting"),
                         {"right": [("mild", "rutting")]})
        self.assertEqual(parse(condi_discribe="Left side: moderate rutting, mild transverse cracks (18 total)"),
                         {"left": [("moderate", "rutting"), ("mild", "transverse cracks")]})

    def test_both_sides_and_unlabelled_text_keep_default_scope(self):
        expected = {side: [("severe", "alligator cracking")] for side in ("left", "right")}
        for description in ("Both sides: severe alligator cracking", "severe alligator cracking"):
            with self.subTest(description=description):
                self.assertEqual(parse(condi_discribe=description), expected)

    def test_multiple_clauses_preserve_each_scope(self):
        self.assertEqual(parse(condi_discribe=("both sides: mild rutting; right side: severe potholes; "
                                              "left side: moderate transverse cracks; right side: mild raveling")),
                         {"left": [("mild", "rutting"), ("moderate", "transverse cracks")],
                          "right": [("mild", "rutting"), ("severe", "potholes"), ("mild", "raveling")]})

    def test_existing_dictionary_keeps_untouched_side(self):
        existing = {"left": [("mild", "rutting")], "right": [("mild", "bleeding")]}
        result = parse(existing, "right side: severe potholes")
        self.assertIs(result, existing)
        self.assertEqual(result, {"left": [("mild", "rutting")], "right": [("severe", "potholes")]})

    def test_missing_description_leaves_existing_dictionary_unchanged(self):
        for description in (None, float("nan")):
            existing = {"right": [("mild", "rutting")]}
            self.assertIs(parse(existing, description), existing)
            self.assertEqual(existing, {"right": [("mild", "rutting")]})

    def test_unrecognised_distress_stays_empty_without_cross_side_leak(self):
        self.assertEqual(parse(condi_discribe="left side: inspection pending; right side: severe potholes"),
                         {"left": [], "right": [("severe", "potholes")]})


if __name__ == "__main__":
    unittest.main()
