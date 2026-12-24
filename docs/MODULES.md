# Module guide

The Python modules prepare maintenance tasks and road-network data. The paper's execution model uses those task attributes in a VRPTW and branch-and-price scheduling framework. The executable routing optimizer is not included in this repository.

## Task preparation

| Module | Main responsibility | Inputs | Outputs |
| --- | --- | --- | --- |
| [`workbook_adapters.py`](../workbook_adapters.py) | Read workbook layouts and resolve milepost coordinates by source | Traffic, road-information, distress-mapping and milepost tables | Normalized records, distress-label mappings and coordinates matched to each road and project |
| [`Match_Segments_And_Performance_Metrics.py`](../Match_Segments_And_Performance_Metrics.py) | Match a route interval to inspections and summarize the records | Inspection workbook, road ID and milepost interval | Matched records and indicator dictionary |
| [`processing_mission_data.py`](../processing_mission_data.py) | Parse distress descriptions and group maintenance sections | Maintenance worksheet, milepost coordinates and inspection workbook | `road_MR_missions.pkl`, `new_road_MR_missions.pkl` |
| [`decision_tree_MR.py`](../decision_tree_MR.py) | Evaluate treatment suitability and look up pretreatment | Condition indices, road class, traffic load, distress and severity | Candidate treatments, score triples, costs and pretreatment recommendations |
| [`processing_mission_data_and_decision_tree.py`](../processing_mission_data_and_decision_tree.py) | Combine task records, treatments, procedures and timing | Grouped records, road/traffic tables, procedure lookup and coordinates | Flattened task data, task attributes and exported task tables |
| [`procedure_times.py`](../procedure_times.py) | Match a treatment to one procedure bundle and calculate its duration | Treatment, task distance in km, operation speeds in km/h and pretreatment requirement | Service duration in hours |

`maintenance_options(...)` evaluates the treatment rules without reading files. It returns `(treatment, score_triple, cost)` entries; an empty list means no treatment satisfies the supplied rule conditions.

`decision_tree_rule(...)` adds the spreadsheet-based pretreatment lookup. Its returned entries have the form:

```text
(treatment, (road_class_score, traffic_score, distress_score), cost, pretreatment)
```

A treatment may also carry a more detailed variant description. The suitability score is summed over its three components; the cost orders candidates with the same highest score.

See the [synthetic example](../examples/recommend_maintenance.py) for single and combined distress inputs.

### Current grouping rule

`group_details_by_condition(...)` groups records separately by carriageway side and sorts them by starting milepost. It adds a section while its starting milepost is strictly less than 4 km from the first section's start in that group. Treatment selection happens afterward: task assembly evaluates each section's distress records and takes the lowest-cost first-ranked candidate across the group.

The paper's case-study description instead groups neighboring sections requiring the same treatment when their gap is at most 4 km. The current script does not enforce a common treatment before grouping or measure the gap between neighboring section endpoints. Reconcile this grouping stage with the intended study protocol before using the exported tasks to reproduce the paper's case study.

## Network preparation

| Module | Main responsibility | Data flow |
| --- | --- | --- |
| [`interpolate_milestones.py`](../interpolate_milestones.py) | Filter and inspect road geometry, locate mileposts and export coordinates | Road network + known mileposts → maintenance endpoint locations |
| [`get_topology_batch_dict.py`](../get_topology_batch_dict.py) | Map task endpoints to a directed road graph and calculate shortest paths | GraphML + `flattened_data.pkl` → endpoint paths, distance dictionary and coordinates |
| [`task_topology.py`](../task_topology.py) | Resolve task direction and assemble directed connections | Task entry/exit endpoints + road distances → task arcs and entry coordinates |
| [`generating_topology.py`](../generating_topology.py) | Export task-level travel quantities and coordinate tables | Endpoint distances + `MR_info.pkl` → task-to-task travel data |

The shortest-path module uses road-edge `length` values in metres. Task-level assembly divides distance by 1,000 and by the assumed speed of 60 km/h to express travel time in hours. Service duration is also in hours; its procedure inputs and endpoint orientation are described in the [input guide](INPUTS.md#task-direction).

`assemble_task_topology(...)` connects depot → entry, exit → the next task's entry, and exit → depot. With `include_processing_time=True`, each incoming arc adds the destination task's service duration once; the return-to-depot arc adds none. With the default `False`, arcs contain travel time only. Keep the two conventions distinct when preparing a routing instance.

## Connecting the stages

Task processing and network processing exchange intermediate records:

```text
Inspection records → interval matching → grouped maintenance records
                                                     ↓
Treatment + procedure tables → flattened task endpoints
                                                     ↓
Road network + milepost coordinates → shortest-path distances
                                                     ↓
Grouped records + service durations → task-level routing inputs
```

The scripts contain application-specific input paths and worksheet conventions. Set up the data described in the [input guide](INPUTS.md) before executing a stage. Geographic operations may obtain map data and export derived files, so run the configured stage that produces the intermediate data you need.

## Stage interface

`python MR_package.py --help` lists the preparation stages without loading GIS dependencies or running data processing.

| Stage | Script |
| --- | --- |
| `milestones` | `interpolate_milestones.py` |
| `missions` | `processing_mission_data.py` |
| `recommendations` | `processing_mission_data_and_decision_tree.py` |
| `topology` | `get_topology_batch_dict.py` |
| `task-topology` | `generating_topology.py` |

After configuring the project geometry, producing grouped mission records and setting task directions, task recommendations and road-network topology exchange data in this order:

```bash
python MR_package.py recommendations --prepare-only
python MR_package.py topology
```

Then complete recommendations with the left-side direction verified from the source records:

| Verified left-side direction | Completion command |
| --- | --- |
| `ori_point_index` → `des_point_index` | `python MR_package.py recommendations --left-orientation forward` |
| `des_point_index` → `ori_point_index` | `python MR_package.py recommendations --left-orientation reverse` |

When every task already supplies its own orientation, use `python MR_package.py recommendations` without a global direction option. For mixed left-side directions, record each task's orientation separately.

The first command writes `pkl/flattened_data.pkl` with the task endpoints. The topology stage consumes those endpoints and the configured GraphML network, then writes `pkl/topology_dict.pkl` and `pkl/coords_dict.pkl`. The final recommendation stage combines those network quantities with the treatment records and writes `pkl/MR_info.pkl`, `pkl/topology_MR.pkl` and `pkl/MR_coords_dict.pkl`. Its `topology_MR.pkl` arcs include destination-task service duration. `MR_info.pkl` retains resolved `entry_point_index` and `exit_point_index` values for each executable task, so later exports reuse the selected direction.

`task-topology` reassembles the prepared records and writes `pkl/topology_MR_data.pkl`, `pkl/MR_coords_dict.pkl` and `xlsx/topology_MR_data.xlsx`. For task records written by `recommendations`, no direction option needs to be repeated. For older records without resolved endpoints or orientation, supply `--left-orientation forward` or `--left-orientation reverse` as appropriate. It exports travel time only by default. Add `--include-processing-time` to include the destination task's service duration in each incoming arc. Both output conventions use hours. When using a topology that already includes service, do not add the same service duration again in a downstream routing model.

## Relation to the paper

| Paper component | Repository entry |
| --- | --- |
| Rule-based treatment generation and pretreatment lookup | Treatment and task-preparation modules above |
| Milepost mapping and network reconstruction | Milepost and shortest-path modules above |
| Entry–maintenance–exit service representation | [Framework explanation and task-network figure](../README.md#research-framework) |
| VRPTW formulation, column generation and branching | [Published paper](https://doi.org/10.1080/10298436.2026.2708283) |
| Work-hour, service-duration and resource-cap experiments | [Paper case study](../README.md#case-study-in-the-paper) |

[Back to README](../README.md)
