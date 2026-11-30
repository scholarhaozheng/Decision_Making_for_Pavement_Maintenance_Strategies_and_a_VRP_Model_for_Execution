"""Maintenance rules and stage interfaces, without GIS downloads or case execution."""

import ast
from contextlib import redirect_stderr
import importlib.util
import io
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import decision_tree_MR as rules
import MR_package

ROOT = Path(__file__).resolve().parents[1]


def options(distress, *, pci=95, rdi=95, sri=90, road="Highway", traffic="Light"):
    return rules.maintenance_options(pci, 90, rdi, sri, road, traffic, distress)


def names(result):
    return [item[0][0] if isinstance(item[0], tuple) else item[0] for item in result]


class RuleTests(unittest.TestCase):
    def test_weathering_only_matches_fog_sealing(self):
        self.assertEqual(options("Mottled Surface"), [("Fog Sealing", (1, 1, 1), 9.8)])

    def test_skid_distress_does_not_match_weathering_rule(self):
        result = options("Skid Resistance Loss")
        self.assertNotIn("Fog Sealing", names(result))
        self.assertEqual(names(result)[0], "Micro-Surfacing")

    def test_single_and_collection_inputs_agree(self):
        expected = options("Pavement Seepage")
        self.assertEqual(options(("Pavement Seepage",)), expected)
        self.assertEqual(options(["Pavement Seepage", "Pavement Seepage"]), expected)

    def test_combined_distress_matches_either_applicability(self):
        result = names(options(("Mottled Surface", "Skid Resistance Loss")))
        self.assertIn("Fog Sealing", result)
        self.assertIn("Micro-Surfacing", result)

    def test_no_applicable_distress_returns_empty_list(self):
        self.assertEqual(options("Unlisted distress"), [])
        with patch.object(rules, "load_excel", side_effect=AssertionError("Unexpected workbook I/O")):
            self.assertEqual(rules.decision_tree_rule(
                95, 90, 95, 90, "Highway", "Light", "Unlisted distress", "Cracking", "Light", False), [])

    def test_fog_thresholds_include_their_lower_bounds(self):
        self.assertEqual(names(options("Mottled Surface", pci=93, rdi=93, sri=80)), ["Fog Sealing"])
        for changes in ({"pci": 92.99}, {"rdi": 92.99}, {"sri": 79.99}):
            with self.subTest(changes=changes):
                self.assertNotIn("Fog Sealing", names(options("Mottled Surface", **changes)))

    def test_micro_surfacing_variants_do_not_overlap_at_90(self):
        for rdi, description in ((89.99, "Micro-Surfacing (fill ruts before sealing)"), (90, "Micro-Surfacing")):
            with self.subTest(rdi=rdi):
                variants = [name for name, _, _ in options("Skid Resistance Loss", rdi=rdi)
                            if isinstance(name, tuple) and name[0] == "Micro-Surfacing"]
                self.assertEqual(variants, [("Micro-Surfacing", description)])

    def test_existing_structural_rehabilitation_threshold(self):
        self.assertEqual(names(options("Skid Resistance Loss", pci=60, rdi=60)), ["Structural Rehabilitation"])

    def test_road_and_traffic_aliases(self):
        for alias, canonical in (("Expressway", "Highway"), ("Grade 1", "First Class"),
                                 ("Grade 2", "Second Class"), ("Grade 3", "Third Class"),
                                 ("Grade 4", "Fourth Class")):
            with self.subTest(road=alias):
                self.assertEqual(options("Pavement Seepage", road=alias, traffic="Medium"),
                                 options("Pavement Seepage", road=canonical, traffic="Moderate"))
        self.assertEqual(rules.normalize_road_type('Secondary'), 'Second Class')

    def test_distress_mapping_aliases_preserve_multiple_labels(self):
        mapping = {'longitudinal cracking': ('Pavement Seepage', 'Pavement Unevenness'),
                   'transverse cracking': ('Pavement Seepage', 'Pavement Unevenness'),
                   'settlement, waviness, and buckling': ('Pavement Unevenness',),
                   'bleeding': ('Loss of Skid Resistance',)}
        self.assertEqual(rules.distress_types_for(mapping, 'both transverse and longitudinal cracks'),
                         ('Pavement Seepage', 'Pavement Unevenness'))
        self.assertEqual(rules.distress_types_for(mapping, 'settlement'), ('Pavement Unevenness',))
        self.assertEqual(rules.distress_types_for(mapping, 'bleeding'), ('Skid Resistance Loss',))
        with self.assertRaisesRegex(ValueError, 'No distress mapping'):
            rules.distress_types_for(mapping, 'unmapped')

    def test_traffic_category_boundaries(self):
        cases = [(0, "Light"), (3.99, "Light"), (4, "Moderate"), (7.99, "Moderate"),
                 (8, "Heavy"), (18.99, "Heavy"), (19, "Very Heavy"), (49.99, "Very Heavy"),
                 (50, "Extremely Heavy")]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(rules.classify_traffic_load(value), expected)
        for value in (-1, math.nan, math.inf):
            with self.subTest(invalid=value), self.assertRaises(ValueError):
                rules.classify_traffic_load(value)

    def test_invalid_indices_and_categories(self):
        for value in (-0.1, 100.1, math.nan, math.inf):
            with self.subTest(pci=value), self.assertRaises(ValueError):
                options("Pavement Seepage", pci=value)
        with self.assertRaises(ValueError):
            options("Pavement Seepage", road="Unspecified")
        with self.assertRaises(ValueError):
            options("Pavement Seepage", traffic="Unspecified")
        with self.assertRaises(ValueError):
            options([])

    def test_scores_costs_and_unique_techniques_across_categories(self):
        for road in ("Highway", "First Class", "Second Class", "Third Class", "Fourth Class"):
            for traffic in ("Light", "Moderate", "Heavy", "Very Heavy", "Extremely Heavy"):
                for distress in ("Mottled Surface", "Pavement Seepage", "Asphalt Aging",
                                 "Skid Resistance Loss", "Pavement Abrasion", "Pavement Unevenness"):
                    for pci, rdi in ((60, 60), (75, 75), (80, 80), (85, 89), (90, 90), (95, 95)):
                        with self.subTest(road=road, traffic=traffic, distress=distress, pci=pci, rdi=rdi):
                            result = options(distress, road=road, traffic=traffic, pci=pci, rdi=rdi)
                            costs = [cost for _, _, cost in result]
                            self.assertEqual(costs, sorted(costs))
                            self.assertTrue(all(math.isfinite(cost) and cost >= 0 for cost in costs))
                            self.assertEqual(len(names(result)), len(set(names(result))))
                            self.assertLessEqual(len({sum(scores) for _, scores, _ in result}), 1)

    def test_no_constant_truthy_operands_in_rule_conditions(self):
        tree = ast.parse((ROOT / "decision_tree_MR.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.BoolOp):
                self.assertFalse(any(isinstance(value, ast.Constant) and isinstance(value.value, str)
                                     for value in node.values))


@unittest.skipUnless(importlib.util.find_spec("pandas") is not None, "pandas is needed for table lookup checks")
class PreprocessingTests(unittest.TestCase):
    def test_technique_alias_and_severity_case(self):
        import pandas as pd
        manager = rules.SuggestionsManager(False)
        manager.preprocessing_data = pd.DataFrame([
            {"Classification": "Alligator Cracking", "Distress Severity": "Medium", "Fog Seal": "△"}])
        self.assertEqual(manager.get_maintenance_recommendation("alligator cracking", "moderate", "Fog Sealing"), "△")
        self.assertIsNone(manager.get_maintenance_recommendation("alligator cracking", "Light", "Fog Sealing"))
        self.assertIsNone(manager.get_maintenance_recommendation("alligator cracking", "Medium", "Overlay"))

    def test_conflicting_rows_do_not_select_an_arbitrary_value(self):
        import pandas as pd
        manager = rules.SuggestionsManager(False)
        manager.preprocessing_data = pd.DataFrame([
            {"Classification": "Alligator Cracking", "Distress Severity": "Light", "Fog Seal": "✓"},
            {"Classification": "Alligator Cracking", "Distress Severity": "Light", "Fog Seal": "×"}])
        self.assertIsNone(manager.get_maintenance_recommendation("Alligator Cracking", "Light", "Fog Sealing"))

    @unittest.skipUnless(importlib.util.find_spec("openpyxl") is not None, "openpyxl is needed for the supplied workbook")
    def test_supplied_workbook_from_another_directory(self):
        previous = Path.cwd()
        try:
            os.chdir(ROOT.parent)
            result = rules.decision_tree_rule(95, 90, 95, 90, "Highway", "Light", "Mottled Surface",
                                              "Alligator Cracking", "Medium", False)
        finally:
            os.chdir(previous)
        self.assertEqual(result, [("Fog Sealing", (1, 1, 1), 9.8, "Preprocessing optional")])


class StageTests(unittest.TestCase):
    def test_empty_group_cannot_reuse_a_previous_treatment(self):
        path = ROOT / "processing_mission_data_and_decision_tree.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        guard = next(node for node in ast.walk(tree) if isinstance(node, ast.If)
                     and ast.unparse(node.test) == "not best_MR_suggestions_list")
        namespace = {"best_MR_suggestions_list": [], "sub_mission_key": "M1", "group_index": 2,
                     "min_MR_tuple": ("Previous treatment", (1, 1, 1), 10)}
        with self.assertRaisesRegex(ValueError, "mission M1, group 2"):
            exec(compile(ast.Module(body=[guard], type_ignores=[]), str(path), "exec"), namespace)

    def test_topology_dispatch_runs_main_and_restores_process_state(self):
        previous_directory, previous_argv = Path.cwd(), sys.argv
        observed = []
        def run(path, run_name):
            observed.append((Path(path).name, run_name, Path.cwd(), list(sys.argv)))
        with patch.object(MR_package.runpy, "run_path", side_effect=run):
            MR_package.main(["topology"])
        self.assertEqual(observed[0][:3], ("get_topology_batch_dict.py", "__main__", ROOT))
        self.assertEqual(Path.cwd(), previous_directory)
        self.assertIs(sys.argv, previous_argv)

    def test_prepare_argument_is_forwarded_and_other_stages_reject_it(self):
        observed = []
        with patch.object(MR_package.runpy, "run_path", side_effect=lambda *a, **k: observed.append(list(sys.argv))):
            MR_package.main(["recommendations", "--prepare-only"])
        self.assertEqual(observed[0][1:], ["--prepare-only"])
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            MR_package.main(["topology", "--prepare-only"])
        self.assertEqual(error.exception.code, 2)

    def test_prepare_exit_precedes_topology_reads(self):
        path = ROOT / "processing_mission_data_and_decision_tree.py"
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        guard = next(node for node in tree.body if isinstance(node, ast.If)
                     and ast.unparse(node.test) == "prepare_only")
        namespace = {"prepare_only": True}
        with patch.object(sys, "argv", [str(path), "--prepare-only"]), self.assertRaises(SystemExit) as error:
            exec(compile(ast.Module(body=[guard], type_ignores=[]), str(path), "exec"), namespace)
        self.assertEqual(error.exception.code, 0)
        self.assertLess(source.index("pickle.dump(flattened_data, f)"), source.index("if prepare_only:"))
        self.assertLess(source.index("if prepare_only:"), source.index("topology_dict_path ="))

    def test_topology_output_and_consumers_share_file_names(self):
        expected = {"topology_dict_path": os.path.join("pkl", "topology_dict.pkl"),
                    "coords_dict_path": os.path.join("pkl", "coords_dict.pkl")}
        for filename in ("get_topology_batch_dict.py", "processing_mission_data_and_decision_tree.py"):
            tree = ast.parse((ROOT / filename).read_text(encoding="utf-8"))
            paths = {}
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    key = node.targets[0].id
                    if key in expected and isinstance(node.value, (ast.JoinedStr, ast.Constant)):
                        paths[key] = eval(compile(ast.Expression(node.value), filename, "eval"), {"os": os})
            self.assertEqual(paths, expected)

    def test_destination_coordinates_use_destination_latitude(self):
        path = ROOT / "get_topology_batch_dict.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "process_point_pair")
        graph = SimpleNamespace(nodes={1: {"x": 110, "y": 20}, 2: {"x": 111, "y": 21},
                                       3: {"x": 112, "y": 22}, 4: {"x": 113, "y": 23},
                                       0: {"x": 109, "y": 19}})
        by_coordinates = {(data["x"], data["y"]): node for node, data in graph.nodes.items()}
        namespace = {"ox": SimpleNamespace(nearest_nodes=lambda g, lon, lat: by_coordinates[(lon, lat)]),
                     "add_node_if_far": lambda g, lat, lon, reference: (None, reference)}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"), namespace)
        def point(origin, destination, index):
            return {"min_ori_longitude": graph.nodes[origin]["x"], "min_ori_latitude": graph.nodes[origin]["y"],
                    "max_des_longitude": graph.nodes[destination]["x"], "max_des_latitude": graph.nodes[destination]["y"],
                    "ori_point_index": index, "des_point_index": index + 1}
        _, pairs, coordinates = namespace["process_point_pair"]((point(1, 2, 10), point(3, 4, 20), graph, 0, 0))
        self.assertEqual(coordinates, {10: [110, 20], 11: [111, 21], 20: [112, 22], 21: [113, 23]})
        self.assertIn((10, 21, 1, 4), pairs)
        self.assertIn((21, 0, 4, 0), pairs)

    def test_repeated_endpoints_reuse_attached_nodes(self):
        path = ROOT / "get_topology_batch_dict.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                     and node.name in {"add_node_if_far", "process_point_pair"}]
        class Graph:
            def __init__(self):
                self.nodes = {0: {"x": 0, "y": 0}}
                self.edges = []
            def add_node(self, node, **coordinates):
                self.nodes[node] = coordinates
            def add_edge(self, origin, destination, **attributes):
                self.edges.append((origin, destination, attributes))
        graph = Graph()
        def nearest(g, lon, lat):
            return min(g.nodes, key=lambda node: (g.nodes[node]["x"] - lon)**2 + (g.nodes[node]["y"] - lat)**2)
        namespace = {"ox": SimpleNamespace(nearest_nodes=nearest),
                     "geodesic": lambda a, b: SimpleNamespace(meters=math.dist(a, b) * 111000)}
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), "exec"), namespace)
        first = {"min_ori_longitude": 1, "min_ori_latitude": 1, "max_des_longitude": 2,
                 "max_des_latitude": 3, "ori_point_index": 10, "des_point_index": 11}
        second = {"min_ori_longitude": 1, "min_ori_latitude": 1, "max_des_longitude": 4,
                  "max_des_latitude": 5, "ori_point_index": 20, "des_point_index": 21}
        for a, b in ((first, second), (second, first), (first, first), (second, second)):
            namespace["process_point_pair"]((a, b, graph, 0, 0))
        self.assertEqual(len(graph.nodes), 4)
        self.assertEqual({(n["x"], n["y"]) for n in graph.nodes.values()}, {(0, 0), (1, 1), (2, 3), (4, 5)})
        self.assertEqual(len(graph.edges), 6)


if __name__ == "__main__":
    unittest.main()
