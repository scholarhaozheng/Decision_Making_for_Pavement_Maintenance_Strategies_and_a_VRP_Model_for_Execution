# Input guide

Use the same road identifiers, milepost convention and carriageway labels throughout the input tables. File paths in the scripts are relative to the repository root.

## Supplied table templates

The files under [`xlsx/`](../xlsx/) provide the layouts used for maintenance records and lookup tables.

| File | Information represented |
| --- | --- |
| [mission.csv](../xlsx/mission.csv) | Project and subproject names; road; start/end station; mileage; technical level; pavement width/type; segment condition |
| [Detailed Testing Indicators of the City Highway Management Department.xlsx](../xlsx/Detailed%20Testing%20Indicators%20of%20the%20City%20Highway%20Management%20Department.xlsx) | Route number, roadway and lane, starting/ending milepost, condition indices and distress quantities |
| [Road_Route_Basic_Information_Detail_Table.xlsx](../xlsx/Road_Route_Basic_Information_Detail_Table.xlsx) | Road sections, technical grade, lane count and pavement attributes; the workbook has a multirow header |
| [Observatory_Station_Annual_National_Road_Survey_Data.xlsx](../xlsx/Observatory_Station_Annual_National_Road_Survey_Data.xlsx) | Observation stations, mileage and annual traffic counts by vehicle class |
| [Damage_and_Type_Mapping.xlsx](../xlsx/Damage_and_Type_Mapping.xlsx) | Distress-name mappings used during treatment selection |
| [Road_Surface_Preprocessing.xlsx](../xlsx/Road_Surface_Preprocessing.xlsx) | Pretreatment requirements by distress classification, severity and maintenance method |
| [Disease_Preprocessing_Methods_Matching.xlsx](../xlsx/Disease_Preprocessing_Methods_Matching.xlsx) | Distress and severity paired with preprocessing procedures |
| [Need_what_procedure.xlsx](../xlsx/Need_what_procedure.xlsx) | Treatment methods and their construction procedure bundles |

Keep identifiers as text. Distress names, treatment names and severity labels must match the corresponding lookup keys.

[`workbook_adapters.py`](../workbook_adapters.py) reads the supplied layouts:

- **Traffic counts:** use the `DATA` worksheet when present, otherwise the first worksheet. Space-separated and underscore-separated column names are normalized, including `Station Stake Number` → `Station_Milestone`.
- **Road information:** read the supplied three-row header or a flat named table. The returned fields are `Route_Number`, `Start_Milestone`, `End_Milestone` and `Number_of_Lanes`, using the primary road section.
- **Distress mapping:** the first row is a data record, with no header. Each first-column distress name maps to every nonempty applicability label in the remaining columns.

### Traffic observations and years

Traffic station IDs begin with the four-character road identifier used by the task records. Years must be positive integers; station mileposts must be finite numbers. The five vehicle-flow fields must contain finite, nonnegative numbers, including explicit zeroes where no vehicles were observed. Numeric text is accepted; blanks and unreported values require resolution before treatment selection.

Repeated rows with the same station, year, milepost and five flow values are counted once. Conflicting rows for one station and year raise an error. A station whose milepost changes between years also raises an error: select consistent records or assign distinct identifiers to relocated stations before spatial matching.

The configured calculation is `sum(five vehicle-flow fields) * 365 / 1,000,000` for each supplied year. These converted values are summed across the station's supplied years and then multiplied by the road class's design period. Supply daily-based flow values for the 365-day conversion, and select the observation years deliberately. The script does not infer averaging, growth rates or a representative year.

## Working maintenance worksheet

`mission.csv` illustrates the project records. The `missions` stage reads `xlsx/mission_edit.xlsx` with eleven columns in this order:

```text
Sequence Number, Subproject, Line, Start Station, End Station,
Implementation Mileage, Technical Level, Pavement Width,
Pavement Type, Segment Condition, Treatment Plan
```

The worksheet has two header rows, with data beginning on row 3. Include the final `Treatment Plan` column when preparing the working workbook; the CSV reference contains the first ten fields.

## Road intervals and inspection data

[`MatchSegmentsAndPerformanceMetrics`](../Match_Segments_And_Performance_Metrics.py) reads the first worksheet and uses the following columns to match records:

```text
Route Number · Starting Milepost · Ending Milepost
```

The matching condition is interval overlap on the requested route. When no interval overlaps, the function checks the nearest starting milepost on that same route. The returned pair contains the matched inspection records and a dictionary of summary indicators. An unknown route or a route without usable milepost records raises `ValueError`.

The inspection template includes PCI, IRI, RQI, RD, RDI, WR, PWI, PB, PBI and PQI, together with distress quantities and evaluation grade. These fields describe different pavement properties; keep their units and definitions consistent with the inspection source.

Task assembly reads PCI, RQI and RDI from the inspection summaries. Its current configuration sets SRI to `90` and fills missing PCI, RQI or RDI values with `90`. These settings are in [`processing_mission_data_and_decision_tree.py`](../processing_mission_data_and_decision_tree.py); the pure `maintenance_options(...)` interface receives all four indices explicitly.

Road classes use `Highway`, `First Class`, `Second Class`, `Third Class` and `Fourth Class`, with design periods of 15, 15, 12, 10 and 8 years respectively for the configured traffic-load calculation. `Expressway`, `Grade 1` through `Grade 4`, and the supplied CSV's `Secondary` label map to those classes.

## Pretreatment lookup

The recommendation module reads the `Road_Surface_Preprocessing` worksheet in `Road_Surface_Preprocessing.xlsx`. Its row keys are `Classification` and `Distress Severity`; each treatment has a separate column.

| Cell | Interpretation |
| --- | --- |
| `✓` | No preprocessing required |
| `△` | Preprocessing optional |
| `×` | Preprocessing needed |

An absent or conflicting table entry yields `Preprocessing requirement not specified`, so the returned record distinguishes an unspecified requirement from an explicit pretreatment instruction.

Treatment suitability uses condition thresholds and scores for road class, traffic load and distress applicability. The highest total score determines the candidate set; cost orders tied candidates. The source stores the cost values used by this comparison in [`decision_tree_MR.py`](../decision_tree_MR.py).

## Procedure speeds and service durations

[`Need_what_procedure.xlsx`](../xlsx/Need_what_procedure.xlsx) assigns a procedure bundle to each `Treatment Methods` row. Its operation columns (`Paving`, `Rolling`, `Patching Potholes`, `Spraying`, `Spreading Crushed Stone`, `Construction`, `Milling` and `Other Operations`) contain operational speeds in **km/h**. Blank operation cells mean that operation is absent from the selected bundle.

[`procedure_times.py`](../procedure_times.py) matches a recommendation to one treatment row and computes duration in **hours**:

```text
service duration = 2 h setup + sum(task distance in km / each operation speed in km/h)
```

The configured calculation adds 2 hours when pretreatment is optional or needed. A missing or ambiguous treatment row, an unspecified pretreatment requirement, or an invalid operation speed raises `ValueError`; resolve the relevant lookup record before calculating a duration. A task group with no applicable treatment also raises `ValueError`.

## Task direction

Prepared task records identify their endpoints explicitly. For [`task_topology.py`](../task_topology.py), the direction follows this order:

1. Use both `entry_point_index` and `exit_point_index` when supplied.
2. Otherwise, `orientation="forward"` means `ori_point_index` → `des_point_index`; `orientation="reverse"` reverses those endpoints.
3. A right-side record defaults to forward. A left-side record needs an explicit orientation or the stage option `--left-orientation forward` / `--left-orientation reverse`.

Set this orientation from the source road and carriageway records. A left-side label alone does not establish its direction. Missing direction raises `ValueError`.

The recommendation stage retains the resolved entry and exit IDs in `MR_info.pkl`. Task expansion creates one executable entity per lane pair: two, four and six lanes produce one, two and three copies respectively. Each copy has a `lane_pair_index`; lane counts must be positive even integers. All sections in one maintenance group must have the same lane count. If a group spans a lane-count change, split it into groups with uniform lane counts before task expansion.

The task graph connects depot → entry, exit → the next task's entry, and exit → depot. The depot has index `0`; task IDs must be nonzero. Shortest-path distances remain directed, so a missing or unreachable connection must be resolved in the road network before assembly.

## Application-specific geographic inputs

| Working path | Contents |
| --- | --- |
| `milestone_line_xlsx/<project>_<road>.xlsx` | Known milepost positions for each project and route |
| `milestone_line_xlsx/milestones_coordinates.xlsx` | Interpolated coordinates with `source`, `Kilometer`, `longitude` and `latitude` |
| `shp_data/` | Complete road GIS datasets and the study area's OSM GraphML network |
| `xlsx/mission_edit.xlsx` | Maintenance worksheet consumed by the record-processing script |
| `pkl/` | Generated task groups, coordinates, network paths and task attributes |

`lookup_milepost_coordinates(...)` in [`workbook_adapters.py`](../workbook_adapters.py) matches the requested `Kilometer` within its road source. Exported `source` values use `<project>_<road>` or `<road>`; a matching project-and-road source takes precedence over a bare road source. When a project is supplied, records from another project are excluded. An older table without `source` is usable only when the requested milepost has one distinct coordinate pair. Coordinates must be finite geographic longitude/latitude values within ±180°/±90° respectively. Missing, invalid or ambiguous coordinates raise `ValueError`.

Provide the companion files required by the chosen GIS format together: a shapefile dataset normally comprises `.shp`, `.shx` and `.dbf`, with projection information in `.prj`. Retain the coordinate reference system and the direction of each road segment during preparation.

The scripts use study-area-specific file names and project lists. Configure those paths, worksheet layouts and road identifiers before running the geographic stages. The [module guide](MODULES.md) lists which inputs each stage consumes.

[Back to README](../README.md)
