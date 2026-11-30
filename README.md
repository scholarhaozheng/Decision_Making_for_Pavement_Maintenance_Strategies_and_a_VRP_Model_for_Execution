<h1 align="center">Pavement maintenance scheduling</h1>

<p align="center"><strong>From engineering records to executable maintenance tasks</strong></p>

<p align="center">
  Hao Zheng · Jiantao Li · Yian Zhao · Xi Zhu · Runhua Guo<br>
  <em>International Journal of Pavement Engineering</em> · 2026 · 27(1) · 2708283
</p>

<p align="center">
  <a href="https://doi.org/10.1080/10298436.2026.2708283">Paper</a> ·
  <a href="#quick-example">Quick example</a> ·
  <a href="#research-framework">Framework</a> ·
  <a href="docs/INPUTS.md">Input guide</a> ·
  <a href="docs/MODULES.md">Code map</a> ·
  <a href="#citation">Citation</a>
</p>

This repository provides Python modules for processing road inspection records, selecting maintenance treatments, locating work sites and constructing task-to-task network data. The accompanying paper connects these preparation steps to a vehicle routing problem with time windows (VRPTW) and branch-and-price scheduling.

**Paper:** *An operational scheduling framework for pavement maintenance activities: from rule-based task generation to branch-and-price-based route optimisation.*

## Quick example

Run the synthetic treatment-selection example with Python 3.12. It uses the standard library and does not need map data or spreadsheet dependencies:

```bash
python examples/recommend_maintenance.py
```

The example holds condition indices, road class and traffic load fixed, then changes the distress description:

| Distress input | First candidate | Configured cost |
| --- | --- | ---: |
| Mottled surface | Fog Sealing | 9.8 |
| Skid resistance loss | Micro-Surfacing | 22.5 |
| Skid resistance loss + pavement seepage | Fog Sealing | 9.8 |

The full output lists all candidates tied on the highest suitability score, ordered by their configured costs. The example uses synthetic inputs; the cost values come from the rule module's lookup.

## Research framework

<p align="center">
  <a href="docs/assets/framework.svg">
    <picture>
      <source media="(max-width: 640px)" srcset="docs/assets/framework-mobile.svg">
      <img src="docs/assets/framework.svg" width="1200" alt="Inspection records become treatment-specific tasks, which are located on a road network and passed to a time-window routing model. The Python modules cover task and network preparation; the paper develops the routing model and branch-and-price method.">
    </picture>
  </a>
</p>

1. **Generate maintenance tasks.** Condition indicators, distress descriptions, road class and traffic load guide treatment recommendations. Pretreatment and procedure requirements determine the work attached to each task.
2. **Locate the work.** Milepost records connect maintenance sections to geographic coordinates and the physical road network.
3. **Build routing inputs.** Record each task's entry and exit locations, service duration and transfer travel quantities. The paper's entry–maintenance–exit representation separates network travel from on-site service and assigns service-start restrictions to the maintenance operation.
4. **Schedule execution.** The paper's VRPTW and branch-and-price framework sequences service entities under alternative work-hour policies.

<p align="center">
  <a href="docs/assets/task-network.png">
    <img src="docs/assets/task-network.png" width="760" alt="Task-network representation from the paper: maintenance entities A, B and C connect directed entry and exit nodes, with depot and inter-task travel arcs.">
  </a>
</p>

*Task-network representation from the paper. Maintenance entities are linked to the road network through entry and exit nodes; the depot and inter-task arcs connect the service sequence.*

## Start with the code

| Purpose | Read first |
| --- | --- |
| Treatment recommendation and pretreatment lookup | [Treatment rules](decision_tree_MR.py) |
| Read the supplied workbook layouts | [Workbook readers](workbook_adapters.py) |
| Match inspections to a road interval | [Inspection matching](Match_Segments_And_Performance_Metrics.py) |
| Parse and group maintenance records | [Task records](processing_mission_data.py) |
| Locate mileposts and inspect road geometry | [Mileposts](interpolate_milestones.py) |
| Combine treatment, procedure and duration data | [Task assembly](processing_mission_data_and_decision_tree.py) |
| Compute directed shortest-path distances | [Shortest paths](get_topology_batch_dict.py) |
| Assemble task-level travel data | [Task connections](task_topology.py), [Travel export](generating_topology.py) |

The [module guide](docs/MODULES.md) describes inputs, outputs and the dependencies between these scripts. The [input guide](docs/INPUTS.md) links the supplied table templates to the working data they represent.

Inspect the stage interface and run the included checks:

```bash
python MR_package.py --help
python -m unittest discover -s tests -v
```

`MR_package.py` runs one selected preparation stage. The [stage sequence](docs/MODULES.md#stage-interface) explains how task locations and shortest-path data connect.

### Environment

The [Conda specification](environment.yml) records the Windows Python 3.12 environment and its geospatial packages, including OSMnx, GeoPandas, NetworkX and pandas:

```bash
conda env create -f environment.yml
conda activate osm_env
```

Run commands from the repository root so that the relative `xlsx/`, `shp_data/`, `milestone_line_xlsx/` and `pkl/` paths resolve consistently. Set the road identifiers, study-area paths and procedure inputs for your application before executing the data-processing scripts.

### Input preparation

- **Maintenance and inspection records:** use the layouts in [xlsx/](xlsx/) for road identifiers, milepost intervals, condition indicators and distress descriptions.
- **Treatment information:** provide the treatment-to-procedure and distress-to-pretreatment lookup tables used by the recommendation module.
- **Geographic data:** provide a complete road-network dataset and the milepost coordinates for the selected projects.
- **Working outputs:** keep generated task records, coordinate dictionaries and shortest-path data under `pkl/`; exported tables use `xlsx/`.

The supplied files illustrate table layouts and field names. The [input guide](docs/INPUTS.md) identifies the application-specific records and network files used at each stage.

## Case study in the paper

The paper follows the transformation from **16 planned maintenance projects** to **89 grouped tasks**, then to **97 executable service entities** after lane- or carriageway-specific copies are separated.

| Research question | Operational quantities examined |
| --- | --- |
| How do work-hour policies change the schedule? | Route count, service timing and nighttime-task share |
| How do longer service durations affect operations? | Route workload and routes exceeding the workload benchmark |
| What changes when important roads receive earlier service? | Priority completion, additional routes and exposure trade-offs |
| How do treatment-linked resource caps affect feasibility? | Route-slot demand by resource class |
| How much travel does the schedule require? | Travel distance, fuel use and travel-related CO₂ |

<p align="center">
  <a href="docs/assets/case-study-routes.png">
    <img src="docs/assets/case-study-routes.png" width="680" alt="Paper case-study route map for the daytime-control scenario: 97 service entities, a depot, and 35 colored vehicle routes on the road network.">
  </a>
</p>

*Route map from the paper's daytime-control scenario. Colors distinguish 35 nonempty routes; the red star marks the depot. Open the figure to inspect the service labels and route legend.*

The [paper](https://doi.org/10.1080/10298436.2026.2708283) reports the scheduling experiments and sensitivity analyses. These figures and case-study counts describe the paper's experiments; the table templates in this repository provide the input formats for new applications.

## Repository layout

```text
decision_tree_MR.py                       Treatment rules and pretreatment lookup
Match_Segments_And_Performance_Metrics.py Inspection-to-segment matching
processing_mission_data.py               Maintenance record parsing and grouping
processing_mission_data_and_decision_tree.py
                                        Task attributes and processing times
interpolate_milestones.py                Milepost and road-network operations
get_topology_batch_dict.py               Directed shortest-path preprocessing
generating_topology.py                   Task-level topology export
task_topology.py                         Directed entry/exit task connections
procedure_times.py                      Treatment procedure duration
workbook_adapters.py                     Traffic, road and distress table readers
MR_package.py                           Module entry point
examples/                               Synthetic treatment-selection example
tests/                                  Rule and interface checks
environment.yml                         Conda environment
xlsx/                                   Input table templates
shp/                                    Example road geometry
txt/                                    Road-name reference data
docs/                                   Method, input and module guides
```

## Citation

Download the [BibTeX reference](CITATION.bib), or use:

```bibtex
@article{zheng2026pavement,
  title   = {An operational scheduling framework for pavement maintenance activities: from rule-based task generation to branch-and-price-based route optimisation},
  author  = {Zheng, Hao and Li, Jiantao and Zhao, Yian and Zhu, Xi and Guo, Runhua},
  journal = {International Journal of Pavement Engineering},
  volume  = {27},
  number  = {1},
  pages   = {2708283},
  year    = {2026},
  doi     = {10.1080/10298436.2026.2708283}
}
```

**中文说明：** 本仓库提供路面养护任务解析、方案推荐、里程桩定位和路网拓扑处理模块。论文进一步将养护任务转化为带时间窗的车辆路径规划问题，并使用分支定价方法研究不同作业时段与资源设置下的执行方案。数据准备与模块调用见[输入说明](docs/INPUTS.md)和[代码说明](docs/MODULES.md)。
