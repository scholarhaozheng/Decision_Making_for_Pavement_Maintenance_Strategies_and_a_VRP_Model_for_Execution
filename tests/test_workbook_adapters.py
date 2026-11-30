"""Workbook schema checks using supplied templates and small filled examples."""

import importlib.util
import ast
import math
from pathlib import Path
import tempfile
import unittest

from workbook_adapters import lookup_milepost_coordinates, read_distress_mapping, read_road_information, read_traffic_counts

ROOT = Path(__file__).resolve().parents[1]
WORKBOOKS = ROOT / "xlsx"
HAS_TABLES = all(importlib.util.find_spec(module) is not None for module in ("pandas", "openpyxl"))


@unittest.skipUnless(HAS_TABLES, "pandas and openpyxl are needed for workbook checks")
class WorkbookAdapterTests(unittest.TestCase):
    def setUp(self):
        import pandas as pd
        self.pd = pd
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "records.xlsx"

    def test_supplied_traffic_template_preserves_expected_columns(self):
        result = read_traffic_counts(WORKBOOKS / "Observatory_Station_Annual_National_Road_Survey_Data.xlsx")
        self.assertTrue(result.empty)
        self.assertIn("Observation_Station_ID", result)
        self.assertIn("Station_Milestone", result)
        self.assertIn("Large_Bus_Flow", result)

    def test_space_separated_traffic_fields_are_read(self):
        self.pd.DataFrame([{
            "Year": 2024, "Observation Station ID": "G001-A", "Station Stake Number": 12.5,
            "Large Bus Flow": 10, "Medium Truck Flow": 20, "Large Truck Flow": 30,
            "Extra Large Truck Flow": 40, "Container Flow": 50,
        }]).to_excel(self.path, index=False, sheet_name="Sheet1")
        row = read_traffic_counts(self.path).iloc[0]
        self.assertEqual(row["Observation_Station_ID"], "G001-A")
        self.assertEqual(row["Station_Milestone"], 12.5)
        self.assertEqual(row["Container_Flow"], 50)

    def test_existing_data_sheet_and_underscored_fields_remain_supported(self):
        self.pd.DataFrame([{
            "Year": 2024, "Observation_Station_ID": "G001-B", "Station_Milestone": 25,
            "Large_Bus_Flow": 1, "Medium_Truck_Flow": 2, "Large_Truck_Flow": 3,
            "Extra_Large_Truck_Flow": 4, "Container_Flow": 5,
        }]).to_excel(self.path, index=False, sheet_name="DATA")
        self.assertEqual(read_traffic_counts(self.path).iloc[0]["Station_Milestone"], 25)

    def test_missing_traffic_fields_raise_a_schema_error(self):
        self.pd.DataFrame([{"Year": 2024}]).to_excel(self.path, index=False)
        with self.assertRaisesRegex(ValueError, "Traffic workbook is missing.*Observation_Station_ID"):
            read_traffic_counts(self.path)

    def traffic_record(self, **changes):
        return {"Year": 2024, "Observation_Station_ID": "G001-A", "Station_Milestone": 12,
                "Large_Bus_Flow": 10, "Medium_Truck_Flow": 20, "Large_Truck_Flow": 30,
                "Extra_Large_Truck_Flow": 40, "Container_Flow": 50, **changes}

    def test_numeric_text_traffic_values_are_normalized(self):
        record = self.traffic_record(Year="2024", Large_Bus_Flow="10.5", Station_Milestone="12")
        self.pd.DataFrame([record]).to_excel(self.path, index=False)
        result = read_traffic_counts(self.path).iloc[0]
        self.assertEqual(result["Large_Bus_Flow"], 10.5)
        self.assertEqual(result["Year"], 2024)

    def test_invalid_traffic_values_cannot_cancel_or_propagate(self):
        cases = [("Large_Bus_Flow", -1), ("Medium_Truck_Flow", math.inf),
                 ("Container_Flow", None), ("Large_Truck_Flow", "unknown"),
                 ("Station_Milestone", math.nan), ("Year", 2024.5), ("Year", 0),
                 ("Observation_Station_ID", None), ("Observation_Station_ID", "   ")]
        for field, value in cases:
            with self.subTest(field=field, value=value):
                self.pd.DataFrame([self.traffic_record(**{field: value})]).to_excel(self.path, index=False)
                with self.assertRaises(ValueError):
                    read_traffic_counts(self.path)

    def test_repeated_identical_station_year_rows_do_not_add_observations(self):
        record = self.traffic_record()
        self.pd.DataFrame([record, record]).to_excel(self.path, index=False)
        self.assertEqual(len(read_traffic_counts(self.path)), 1)

    def test_conflicting_station_year_records_are_rejected_in_either_order(self):
        records = [self.traffic_record(), self.traffic_record(Large_Bus_Flow=200)]
        for ordered in (records, records[::-1]):
            self.pd.DataFrame(ordered).to_excel(self.path, index=False)
            with self.assertRaisesRegex(ValueError, "same station and year"):
                read_traffic_counts(self.path)

    def test_station_location_cannot_depend_on_year_row_order(self):
        records = [self.traffic_record(), self.traffic_record(Year=2023, Station_Milestone=40)]
        for ordered in (records, records[::-1]):
            self.pd.DataFrame(ordered).to_excel(self.path, index=False)
            with self.assertRaisesRegex(ValueError, "milepost changes"):
                read_traffic_counts(self.path)

    def test_actual_traffic_aggregation_preserves_the_configured_sum(self):
        source = (ROOT / "processing_mission_data_and_decision_tree.py").read_text(encoding="utf-8")
        function = next(node for node in ast.parse(source).body
                        if isinstance(node, ast.FunctionDef) and node.name == "process_traffic_load_data")
        namespace = {"read_traffic_counts": read_traffic_counts}
        exec(compile(ast.Module(body=[function], type_ignores=[]), "traffic_function", "exec"), namespace)
        records = [self.traffic_record(Year=2023), self.traffic_record(Year=2024)]
        for ordered in (records, records[::-1]):
            self.pd.DataFrame(ordered).to_excel(self.path, index=False)
            station = namespace["process_traffic_load_data"](self.path)["G001"]["G001-A"]
            self.assertAlmostEqual(station["traffic_load"], 2 * 150 * 365 / 1000000)
            self.assertEqual(station["milestone"], 12)
            self.assertEqual(len(station["each_year"]), 2)

    def test_supplied_road_template_has_no_observations(self):
        result = read_road_information(WORKBOOKS / "Road_Route_Basic_Information_Detail_Table.xlsx")
        self.assertTrue(result.empty)
        self.assertEqual(list(result), ["Route_Number", "Start_Milestone", "End_Milestone", "Number_of_Lanes"])

    def test_filled_road_template_uses_primary_route_and_lane_count(self):
        raw = self.pd.read_excel(WORKBOOKS / "Road_Route_Basic_Information_Detail_Table.xlsx", header=None)
        record = [None] * len(raw.columns)
        for column, value in {0: "G001", 5: 10, 6: 20, 11: 4, 27: "G999", 28: 100, 29: 200}.items():
            record[column] = value
        raw.loc[len(raw)] = record
        raw.to_excel(self.path, header=False, index=False)
        self.assertEqual(read_road_information(self.path).iloc[0].to_dict(), {
            "Route_Number": "G001", "Start_Milestone": 10, "End_Milestone": 20, "Number_of_Lanes": 4,
        })

    def test_flat_road_information_is_also_supported(self):
        self.pd.DataFrame([{"Route_Number": "G002", "Start_Milestone": 5,
                            "End_Milestone": 8, "Number_of_Lanes": 2}]).to_excel(self.path, index=False)
        self.assertEqual(read_road_information(self.path).iloc[0]["Number_of_Lanes"], 2)

    def test_distress_mapping_retains_first_row_and_all_mapped_labels(self):
        result = read_distress_mapping(WORKBOOKS / "Damage_and_Type_Mapping.xlsx")
        self.assertEqual(len(result), 9)
        self.assertEqual(result["alligator cracking"], ("Pavement Seepage", "Pavement Unevenness", "Asphalt Aging"))

    def test_repeated_distress_rows_preserve_distinct_labels_in_order(self):
        self.pd.DataFrame([["Cracks", "Pavement Seepage", "Asphalt Aging"],
                           [" cracks ", "Pavement Seepage", "Pavement Unevenness"]]).to_excel(
            self.path, index=False, header=False)
        self.assertEqual(read_distress_mapping(self.path)["cracks"],
                         ("Pavement Seepage", "Asphalt Aging", "Pavement Unevenness"))

    def test_milepost_lookup_uses_project_and_route_before_row_order(self):
        frame = self.pd.DataFrame([
            {"source": "2_G999", "Kilometer": 10, "longitude": 100, "latitude": 20},
            {"source": "2_G001", "Kilometer": 10, "longitude": 105, "latitude": 21},
            {"source": "1_G001", "Kilometer": 10, "longitude": 110, "latitude": 22},
        ])
        self.assertEqual(lookup_milepost_coordinates(frame, 10, "G001", project=1), (110, 22))
        with self.assertRaisesRegex(ValueError, "Ambiguous milepost"):
            lookup_milepost_coordinates(frame, 10, "G001")
        with self.assertRaisesRegex(ValueError, "No milepost coordinates"):
            lookup_milepost_coordinates(frame, 10, "G001", project=3)

    def test_road_level_mileposts_are_supported(self):
        frame = self.pd.DataFrame([
            {"source": "G001", "Kilometer": 10, "longitude": 110, "latitude": 22},
            {"source": "G999", "Kilometer": 10, "longitude": 100, "latitude": 20},
        ])
        self.assertEqual(lookup_milepost_coordinates(frame, 10, "G001", project=1), (110, 22))

    def test_legacy_mileposts_require_unique_coordinates(self):
        frame = self.pd.DataFrame([
            {"Kilometer": 10, "longitude": 110, "latitude": 22},
            {"Kilometer": 10, "longitude": 110, "latitude": 22},
        ])
        self.assertEqual(lookup_milepost_coordinates(frame, 10, "G001"), (110, 22))
        frame.loc[1, "longitude"] = 111
        with self.assertRaisesRegex(ValueError, "Ambiguous milepost"):
            lookup_milepost_coordinates(frame, 10, "G001")

    def test_missing_or_invalid_milepost_coordinates_raise(self):
        frame = self.pd.DataFrame([{"Kilometer": 10, "longitude": 110, "latitude": float("nan")}])
        with self.assertRaisesRegex(ValueError, "Invalid milepost"):
            lookup_milepost_coordinates(frame, 10, "G001")
        with self.assertRaisesRegex(ValueError, "No milepost coordinates"):
            lookup_milepost_coordinates(frame, 20, "G001")

    def test_geographic_coordinates_must_fit_longitude_latitude_bounds(self):
        for longitude, latitude in ((181, 20), (-181, 20), (110, 91), (110, -91)):
            with self.subTest(longitude=longitude, latitude=latitude):
                frame = self.pd.DataFrame([{"Kilometer": 10, "longitude": longitude, "latitude": latitude}])
                with self.assertRaisesRegex(ValueError, "geographic bounds"):
                    lookup_milepost_coordinates(frame, 10, "G001")
        for longitude, latitude in ((-180, -90), (180, 90)):
            frame = self.pd.DataFrame([{"Kilometer": 10, "longitude": longitude, "latitude": latitude}])
            self.assertEqual(lookup_milepost_coordinates(frame, 10, "G001"), (longitude, latitude))


if __name__ == "__main__":
    unittest.main()
