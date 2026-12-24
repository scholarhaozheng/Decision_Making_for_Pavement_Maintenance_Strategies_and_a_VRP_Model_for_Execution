import pickle
import os
import pandas as pd

from decision_tree_MR import decision_tree_rule, classify_traffic_load, normalize_road_type, distress_types_for
from task_topology import assemble_task_topology, task_endpoints, expand_lane_tasks, group_lane_count
from procedure_times import procedure_time_hours
from workbook_adapters import (
    read_traffic_counts, read_road_information, read_distress_mapping, lookup_milepost_coordinates,
)

left_orientation = None
prepare_only = False
if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description="Prepare maintenance tasks and their directed topology")
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--left-orientation', choices=('forward', 'reverse'))
    options = parser.parse_args()
    prepare_only = options.prepare_only
    left_orientation = options.left_orientation

"""
Input Files:
    1. Milestone Coordinates File:
         - Path: milestone_line_xlsx{os.sep}milestones_coordinates.xlsx
         - Content: Contains the geographic coordinates (longitude and latitude) and other related data for each milestone.
    2. Basic Route Information File:
         - Path: xlsx{os.sep}Road_Route_Basic_Information_Detail_Table.xlsx
         - Content: Contains basic information such as the route number and starting/ending milestone values.
    3. Task Grouping Details Data:
         - Path: pkl{os.sep}new_road_MR_missions.pkl
         - Content: Contains the grouping and sectional details for each maintenance and repair (MR) task.
    4. Traffic Load Data File:
         - Path: xlsx{os.sep}Observatory_Station_Annual_National_Road_Survey_Data.xlsx
         - Content: Contains annual traffic flow data from observation stations, which is used to calculate traffic loads.
    5. Construction Procedure Requirements File:
         - Path: xlsx{os.sep}Need_what_procedure.xlsx
         - Content: Contains information on different construction procedures, including the related operations and processing efficiencies.
    6. Damage Type Mapping File:
         - Path: xlsx{os.sep}Damage_and_Type_Mapping.xlsx
         - Content: Used to map the original damage types to predefined pavement distress types.
    7. Topological and Coordinate Data:
         - Paths: pkl{os.sep}topology_dict.pkl and pkl{os.sep}coords_dict.pkl
         - Content: The first file stores the topological distance information between nodes, and the second stores the corresponding coordinate data.

Output Files:
    1. Flattened Task Data:
         - Pickle File: pkl{os.sep}flattened_data.pkl
         - Excel File: xlsx{os.sep}grouped_road_MR_missions.xlsx
         - Content: Integrated detailed information for each maintenance and repair task.
    2. Updated Task Grouping Data:
         - Pickle File: pkl{os.sep}road_MR_missions_all.pkl
    3. Task Information (MR_info):
         - Pickle File: pkl{os.sep}MR_info.pkl
         - Content: Stores the basic information for each maintenance and repair task (determined based on the route and construction plan).
    4. Task Topological Relationships (topology_MR):
         - Pickle File: pkl{os.sep}topology_MR.pkl
         - Excel File: xlsx{os.sep}topology_data.xlsx
         - Content: Stores transfer plus destination service times in hours; return-to-depot arcs include transfer only.
    5. Task Coordinates Dictionary:
         - Pickle File: pkl{os.sep}MR_coords_dict.pkl
         - Content: Stores the geographic coordinates (longitude and latitude) for each task point.

Description:
    This file is used to process road maintenance and repair (MR) task data. Its core functions include:
      - Reading raw data from multiple Excel and pickle files — including milestone coordinates, basic route information,
        traffic load data, construction procedure requirements, task grouping details, as well as topological and coordinate data.
      - Selecting maintenance and repair candidates for each task section based on preset decision tree rules
        (invoked via the decision_tree_MR module) and calculating the corresponding processing time.
      - Integrating and flattening the task data to build the task information (MR_info), task topological relationships (topology_MR),
        and task coordinates dictionary (MR_coords_dict).
      - Saving the results as both Excel and pickle files for subsequent analysis, scheduling optimization, and visualization.

Dependencies:
    - Python standard library (pickle, os, argparse)
    - pandas and openpyxl (Excel input/output)
    - decision_tree_MR, procedure_times, task_topology, workbook_adapters (local modules)

Notes:
    - Before running, ensure that all input file paths, file names, and sheet names are correct.
    - Some data processing logic (such as for traffic load and construction procedures) might need adjustments based on actual requirements.
    - The generated pickle and Excel files provide a data foundation for subsequent analysis, scheduling optimization, and visualization.
    - Ensure that all required third-party libraries are installed and compatible with the current Python version.

================================================================================
"""

milestones_coordinates_path = f"milestone_line_xlsx{os.sep}milestones_coordinates.xlsx"
line_num_file_path = f'xlsx{os.sep}Road_Route_Basic_Information_Detail_Table.xlsx'
traffic_load_file_path = f'xlsx{os.sep}Observatory_Station_Annual_National_Road_Survey_Data.xlsx'
Needed_procedure_file = f'xlsx{os.sep}Need_what_procedure.xlsx'

milestones_coordinates = pd.read_excel(milestones_coordinates_path, sheet_name=0)
file_path = f"pkl{os.sep}new_road_MR_missions.pkl"
print_or_not = False
with open(file_path, 'rb') as file:
    new_road_MR_missions = pickle.load(file)


def process_traffic_load_data(traffic_load_file_path):
    traffic_load_data = read_traffic_counts(traffic_load_file_path)
    if traffic_load_data.empty:
        raise ValueError("Traffic workbook contains no observations; populate the project template")
    traffic_load_data['line_name'] = traffic_load_data['Observation_Station_ID'].str[:4]
    traffic_load_dict = {}

    for _, row in traffic_load_data.iterrows():
        line_name_key = row['line_name']
        station_number = row['Observation_Station_ID']
        year = row['Year']

        if line_name_key not in traffic_load_dict:
            traffic_load_dict[line_name_key] = {}

        if station_number not in traffic_load_dict[line_name_key]:
            traffic_load_dict[line_name_key][station_number] = {}
            traffic_load_dict[line_name_key][station_number]["each_year"] = {}

        traffic_load_dict[line_name_key][station_number]["each_year"][year] = row.to_dict()

    for line_name_key, line_data in traffic_load_dict.items():
        for station_number, year_data in line_data.items():
            traffic_load = 0
            for year, row_data in year_data["each_year"].items():
                flow_value = (
                                     row_data.get('Large_Bus_Flow', 0) +
                                     row_data.get('Medium_Truck_Flow', 0) +
                                     row_data.get('Large_Truck_Flow', 0) +
                                     row_data.get('Extra_Large_Truck_Flow', 0) +
                                     row_data.get('Container_Flow', 0)
                             ) * 365 / 1000000

                row_data['Annual_Traffic_Load'] = flow_value
                traffic_load += flow_value

            year_data["traffic_load"] = traffic_load
            year_data["milestone"] = year_data["each_year"][year]["Station_Milestone"]

    return traffic_load_dict


traffic_load_dict = process_traffic_load_data(traffic_load_file_path)
line_num_data = read_road_information(line_num_file_path)
if line_num_data.empty:
    raise ValueError("Road information workbook contains no observations; populate the project template")
damage_type_mapping = read_distress_mapping(f'xlsx{os.sep}Damage_and_Type_Mapping.xlsx')
flattened_data = []
group_index = 1
point_index = 1
for sub_mission_key, sub_mission_value in new_road_MR_missions.items():
    route_traffic = traffic_load_dict.get(sub_mission_value["line_name"])
    if not route_traffic:
        raise ValueError("No traffic observations for route " + str(sub_mission_value["line_name"]))
    for left_or_right, groups in sub_mission_value["grouped_details"].items():
        for group in groups:
            min_ori_longitude, min_ori_latitude = lookup_milepost_coordinates(
                milestones_coordinates, group["min_ori_milestone"],
                sub_mission_value["line_name"], project=sub_mission_key,
            )
            ori_point_index = point_index
            point_index = point_index + 1

            max_des_longitude, max_des_latitude = lookup_milepost_coordinates(
                milestones_coordinates, group["max_des_milestone"],
                sub_mission_value["line_name"], project=sub_mission_key,
            )
            des_point_index = point_index
            point_index = point_index + 1

            best_MR_suggestions_list = []

            for sections in group["group_details"]:
                matching_line_num_row = line_num_data[
                    (line_num_data['Route_Number'] == sub_mission_value["line_name"]) &
                    (line_num_data['Start_Milestone'] <= sections["ori_milestone"]) &
                    (line_num_data['End_Milestone'] >= sections["des_milestone"])
                    ]
                if matching_line_num_row.empty:
                    df_routes_filtered = line_num_data[
                        line_num_data['Route_Number'] == sub_mission_value["line_name"]].copy()
                    if df_routes_filtered.empty:
                        raise ValueError("No road information for route " + str(sub_mission_value["line_name"]))
                    df_routes_filtered['distance'] = abs(
                        df_routes_filtered['Start_Milestone'] - sections["ori_milestone"])
                    nearest_row = df_routes_filtered.sort_values('distance').iloc[0]
                    sections["line_num"] = nearest_row['Number_of_Lanes']
                else:
                    sections["line_num"] = matching_line_num_row.iloc[0]['Number_of_Lanes']
                EXIST_OR_NOT = False
                closest_section = None
                closest_distance = float('inf')

                for section_key, traffic_load_section_value in route_traffic.items():
                    if ((traffic_load_section_value["milestone"] >= sections["ori_milestone"]) and
                            (traffic_load_section_value["milestone"] <= sections["des_milestone"])):
                        EXIST_OR_NOT = True
                        sections["traffic_load"] = traffic_load_section_value["traffic_load"]
                        break

                    distance = abs(traffic_load_section_value["milestone"] - sections["ori_milestone"])
                    if distance < closest_distance:
                        closest_distance = distance
                        closest_section = traffic_load_section_value

                if not EXIST_OR_NOT and closest_section:
                    sections["traffic_load"] = closest_section["traffic_load"]

                PCI = sections["index_details"]["PCI"]
                RQI = sections["index_details"]["RQI"]
                RDI = sections["index_details"]["RDI"]
                SRI = 90
                road_type = normalize_road_type(sections['tech_grade'])
                design_use_year = {"Highway": 15, "First Class": 15, "Second Class": 12,
                                   "Third Class": 10, "Fourth Class": 8}[road_type]

                Traffic_Load = sections['traffic_load'] * design_use_year
                Traffic_Load_Type = classify_traffic_load(Traffic_Load)

                for severity, damage_type in sections['condi_detail'].get(left_or_right, []):
                    damage_severity = {"mild": "Light", "moderate": "Medium", "severe": "Heavy"}.get(
                        str(severity).casefold(), severity)

                    if damage_type.casefold() != "alligator cracking":
                        if damage_severity == "Medium":
                            damage_severity = "Heavy"
                    if damage_type.casefold() == "cracks":
                        damage_type = "Block Cracking"
                    Pavement_Distress_Type = distress_types_for(damage_type_mapping, damage_type)

                    if pd.isna(RDI):
                        RDI = 90
                    if pd.isna(PCI):
                        PCI = 90
                    if pd.isna(RQI):
                        RQI = 90
                    if pd.isna(SRI):
                        SRI = 90

                    best_MR_suggestions = decision_tree_rule(PCI, RQI, RDI, SRI, road_type, Traffic_Load_Type,
                                                             Pavement_Distress_Type, damage_type, damage_severity,
                                                             print_or_not)

                    if best_MR_suggestions:
                        best_MR_suggestions_list.append(best_MR_suggestions[0])

            if not best_MR_suggestions_list:
                raise ValueError(f"No applicable maintenance technique for mission {sub_mission_key}, group {group_index}")
            lane_count = group_lane_count(group["group_details"])
            min_MR_tuple = min(best_MR_suggestions_list, key=lambda x: x[2])
            Needed_procedure_df = pd.read_excel(Needed_procedure_file)
            processing_time = procedure_time_hours(
                Needed_procedure_df, min_MR_tuple[0], group["total_MR_distance"], min_MR_tuple[3]
            )

            flattened_data.append({
                "main_key": sub_mission_key,
                "group_index": group_index,
                "line_name": sub_mission_value['line_name'],
                "left_or_right": left_or_right,
                "orientation": group.get("orientation") or (left_orientation if left_or_right == "left" else "forward"),
                "ori_point_index": ori_point_index,
                "min_ori_milestone": group["min_ori_milestone"],
                "min_ori_longitude": min_ori_longitude,
                "min_ori_latitude": min_ori_latitude,
                "des_point_index": des_point_index,
                "max_des_milestone": group["max_des_milestone"],
                "max_des_longitude": max_des_longitude,
                "max_des_latitude": max_des_latitude,
                "total_MR_distance": group["total_MR_distance"],
                "line_num": lane_count,
                "MR_method": min_MR_tuple[0],
                "pre_processing": min_MR_tuple[3],
                "processing_time": processing_time
            })

            group_index = group_index + 1

output_file = f'pkl{os.sep}road_MR_missions_all.pkl'
with open(output_file, 'wb') as f:
    pickle.dump(new_road_MR_missions, f)

output_file = f'pkl{os.sep}flattened_data.pkl'
with open(output_file, 'wb') as f:
    pickle.dump(flattened_data, f)

grouped_road_MR_data = pd.DataFrame(flattened_data)
grouped_road_MR_missions_path = f'xlsx{os.sep}grouped_road_MR_missions.xlsx'
grouped_road_MR_data.to_excel(grouped_road_MR_missions_path, index=False)

print(f"Grouped mission_data saved to: {grouped_road_MR_missions_path}")

# Prepare task locations before building their road-network topology.
if prepare_only:
    raise SystemExit(0)

topology_dict_path = f'pkl{os.sep}topology_dict.pkl'
with open(topology_dict_path, 'rb') as file:
    topology_dict = pickle.load(file)

coords_dict_path = f'pkl{os.sep}coords_dict.pkl'
with open(coords_dict_path, "rb") as file:
    coords_dict = pickle.load(file)

MR_info = expand_lane_tasks(grouped_road_MR_data.to_dict('records'))

for task in MR_info.values():
    entry, exit_ = task_endpoints(task, left_orientation)
    task['entry_point_index'] = entry
    task['exit_point_index'] = exit_

topology_MR, MR_coords_dict = assemble_task_topology(
    MR_info, topology_dict, coords_dict, include_processing_time=True,
    left_orientation=left_orientation,
)

MR_info_path = f'pkl{os.sep}MR_info.pkl'
topology_MR_path = f'pkl{os.sep}topology_MR.pkl'
MR_coords_dict_path = f'pkl{os.sep}MR_coords_dict.pkl'

with open(MR_info_path, 'wb') as file:
    pickle.dump(MR_info, file)

with open(topology_MR_path, 'wb') as file:
    pickle.dump(topology_MR, file)

with open(MR_coords_dict_path, 'wb') as file:
    pickle.dump(MR_coords_dict, file)

df_topology_MR = pd.DataFrame(list(topology_MR.items()), columns=['Node Pair', 'Travel and service time (hours)'])

output_file = f'xlsx{os.sep}topology_data.xlsx'
df_topology_MR.to_excel(output_file, index=False)
