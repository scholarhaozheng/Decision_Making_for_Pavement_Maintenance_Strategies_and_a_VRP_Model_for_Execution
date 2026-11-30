"""Directed endpoint, travel/service and treatment-duration examples."""

import importlib.util
import math
from pathlib import Path
import pickle
import tempfile
import unittest

from task_topology import assemble_task_topology, task_endpoints, travel_time_hours, expand_lane_tasks, group_lane_count
from procedure_times import PROCEDURE_LABELS, procedure_time_hours

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    tasks = {
        1: {"left_or_right": "right", "ori_point_index": 11, "des_point_index": 12, "processing_time": 2},
        2: {"left_or_right": "left", "ori_point_index": 21, "des_point_index": 22,
            "entry_point_index": 22, "exit_point_index": 21, "processing_time": 3},
    }
    distances = {(0, 11): 6000, (12, 0): 12000, (0, 22): 18000,
                 (21, 0): 24000, (12, 22): 30000, (21, 11): 36000}
    coordinates = {key: [110 + key / 100, 20 + key / 100] for key in (0, 11, 12, 21, 22)}
    return tasks, distances, coordinates


class TaskTopologyTests(unittest.TestCase):
    def test_group_lane_count_cannot_use_only_the_last_section(self):
        self.assertEqual(group_lane_count([{"line_num": 4}, {"line_num": "4"}]), 4)
        with self.assertRaisesRegex(ValueError, "different lane counts"):
            group_lane_count([{"line_num": 2}, {"line_num": 4}])
        with self.assertRaisesRegex(ValueError, "no sections"):
            group_lane_count([])
        with self.assertRaisesRegex(ValueError, "positive even"):
            group_lane_count([{"line_num": 3}])

    def test_lane_pair_expansion_includes_six_lane_groups(self):
        records = [{"line_num": lanes, "group": group} for group, lanes in
                   enumerate([2] * 83 + [4] * 4 + [6] * 2)]
        result = expand_lane_tasks(records)
        self.assertEqual(len(result), 97)
        self.assertEqual([r['lane_pair_index'] for r in result.values() if r['group'] == 88], [1, 2, 3])
        self.assertNotIn('lane_pair_index', records[0])
        for invalid in (0, -2, 3, 2.5, math.nan):
            with self.subTest(lanes=invalid), self.assertRaises(ValueError):
                expand_lane_tasks([{"line_num": invalid}])

    def test_directed_depot_and_task_connections(self):
        tasks, distances, coordinates = fixture()
        result, points = assemble_task_topology(tasks, distances, coordinates)
        self.assertEqual(result, {(0, 1): 0.1, (1, 0): 0.2, (1, 2): 0.5,
                                  (0, 2): 0.3, (2, 0): 0.4, (2, 1): 0.6})
        self.assertEqual(points[2], coordinates[22])

    def test_destination_processing_time_added_once(self):
        tasks, distances, coordinates = fixture()
        result, _ = assemble_task_topology(tasks, distances, coordinates, include_processing_time=True)
        self.assertEqual(result, {(0, 1): 2.1, (1, 0): 0.2, (1, 2): 3.5,
                                  (0, 2): 3.3, (2, 0): 0.4, (2, 1): 2.6})

    def test_left_direction_requires_explicit_configuration(self):
        task = {"left_or_right": "left", "ori_point_index": 21, "des_point_index": 22}
        with self.assertRaisesRegex(ValueError, "direction is unspecified"):
            task_endpoints(task)
        self.assertEqual(task_endpoints(task, "reverse"), (22, 21))
        self.assertEqual(task_endpoints(task, "forward"), (21, 22))
        self.assertEqual(task_endpoints({**task, "orientation": "reverse"}), (22, 21))

    def test_explicit_endpoints_take_precedence(self):
        task = {"left_or_right": "left", "entry_point_index": 22, "exit_point_index": 21}
        self.assertEqual(task_endpoints(task, "forward"), (22, 21))
        with self.assertRaisesRegex(ValueError, "Both"):
            task_endpoints({"entry_point_index": 22})

    def test_missing_distance_is_not_zero(self):
        tasks, distances, coordinates = fixture()
        del distances[(12, 22)]
        with self.assertRaisesRegex(KeyError, "12 -> 22"):
            assemble_task_topology(tasks, distances, coordinates)

    def test_distance_units_and_invalid_connections(self):
        self.assertEqual(travel_time_hours({(1, 2): 60000}, 1, 2), 1)
        self.assertEqual(travel_time_hours({(1, 2): 1500}, 1, 2), 0.025)
        self.assertEqual(travel_time_hours({}, 1, 1), 0)
        for value in (-1, math.nan, math.inf):
            with self.subTest(value=value), self.assertRaises(ValueError):
                travel_time_hours({(1, 2): value}, 1, 2)
        with self.assertRaises(ValueError):
            travel_time_hours({(1, 2): 1}, 1, 2, speed_kmh=0)

    @unittest.skipUnless(importlib.util.find_spec("pandas") and importlib.util.find_spec("openpyxl"),
                         "pandas/openpyxl are needed for the export fixture")
    def test_export_writes_the_declared_pickle_and_spreadsheet(self):
        from generating_topology import main
        tasks, distances, coordinates = fixture()
        temporary_root = Path(tempfile.gettempdir()).resolve()
        with tempfile.TemporaryDirectory(prefix="pavement-task-") as directory:
            root = Path(directory).resolve()
            self.assertIn(temporary_root, root.parents)
            (root / "pkl").mkdir()
            for name, value in (("MR_info.pkl", tasks), ("coords_dict.pkl", coordinates), ("topology_dict.pkl", distances)):
                with (root / "pkl" / name).open("wb") as stream:
                    pickle.dump(value, stream)
            result = main(root)
            with (root / "pkl" / "topology_MR_data.pkl").open("rb") as stream:
                self.assertEqual(pickle.load(stream), result)
            with (root / "pkl" / "MR_info.pkl").open("rb") as stream:
                self.assertEqual(pickle.load(stream), tasks)
            self.assertTrue((root / "pkl" / "MR_coords_dict.pkl").is_file())
            self.assertTrue((root / "xlsx" / "topology_MR_data.xlsx").is_file())


@unittest.skipUnless(importlib.util.find_spec("pandas") and importlib.util.find_spec("openpyxl"),
                     "pandas/openpyxl are needed for procedure-table checks")
class ProcedureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pandas as pd
        cls.table = pd.read_excel(ROOT / "xlsx" / "Need_what_procedure.xlsx")

    def test_all_rule_techniques_have_one_procedure_bundle(self):
        self.assertEqual(len(PROCEDURE_LABELS), 14)
        for technique in PROCEDURE_LABELS:
            with self.subTest(technique=technique):
                duration = procedure_time_hours(self.table, technique, 1, "No preprocessing required")
                self.assertTrue(math.isfinite(duration) and duration > 2)

    def test_micro_variants_do_not_merge_operation_rates(self):
        plain = ("Micro-Surfacing", "Micro-Surfacing")
        ruts = ("Micro-Surfacing", "Micro-Surfacing (fill ruts before sealing)")
        self.assertEqual(procedure_time_hours(self.table, plain, 4, "No preprocessing required"), 4)
        self.assertEqual(procedure_time_hours(self.table, ruts, 4, "No preprocessing required"), 8)

    def test_overlay_does_not_match_thin_or_sealing_overlay(self):
        expected = 2 + 3 / 0.6 + 3 / 3.2
        self.assertEqual(procedure_time_hours(self.table, "Overlay", 3, "No preprocessing required"), expected)

    def test_setup_and_preprocessing_hours(self):
        self.assertEqual(procedure_time_hours(self.table, "Fog Sealing", 4, "No preprocessing required"), 3)
        self.assertEqual(procedure_time_hours(self.table, "Fog Sealing", 4, "Preprocessing optional"), 5)
        self.assertEqual(procedure_time_hours(self.table, "Fog Sealing", 4, "Preprocessing needed"), 5)

    def test_ambiguous_missing_or_invalid_procedures_fail(self):
        import pandas as pd
        repeated = pd.concat([self.table, self.table.iloc[[0]]], ignore_index=True)
        for table in (repeated, self.table.iloc[1:]):
            with self.subTest(rows=len(table)), self.assertRaisesRegex(ValueError, "exactly one"):
                procedure_time_hours(table, "Fog Sealing", 1, "No preprocessing required")
        with self.assertRaisesRegex(ValueError, "specified preprocessing"):
            procedure_time_hours(self.table, "Fog Sealing", 1, "Preprocessing requirement not specified")
        invalid = self.table.copy()
        invalid.loc[0, "Spraying"] = 0
        with self.assertRaisesRegex(ValueError, "positive operation speeds"):
            procedure_time_hours(invalid, "Fog Sealing", 1, "No preprocessing required")


if __name__ == "__main__":
    unittest.main()
