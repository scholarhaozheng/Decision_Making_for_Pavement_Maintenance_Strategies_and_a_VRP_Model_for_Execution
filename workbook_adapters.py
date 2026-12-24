"""Read the supplied traffic, road and distress workbook layouts."""

import math
import re


def _column_key(value):
    return re.sub(r"\s+", "_", str(value).strip()).casefold()


def read_traffic_counts(path):
    """Return traffic counts with the column names used by task preparation."""
    import pandas as pd

    with pd.ExcelFile(path) as workbook:
        sheet = "DATA" if "DATA" in workbook.sheet_names else workbook.sheet_names[0]
        frame = pd.read_excel(workbook, sheet_name=sheet)
    required = (
        "Year", "Observation_Station_ID", "Station_Milestone", "Large_Bus_Flow",
        "Medium_Truck_Flow", "Large_Truck_Flow", "Extra_Large_Truck_Flow", "Container_Flow",
    )
    aliases = {_column_key(name): name for name in required}
    aliases["station_stake_number"] = "Station_Milestone"
    frame = frame.rename(columns={column: aliases.get(_column_key(column), column) for column in frame.columns})
    missing = [name for name in required if name not in frame.columns]
    if missing:
        raise ValueError("Traffic workbook is missing columns: " + ", ".join(missing))
    if frame.columns.duplicated().any():
        raise ValueError("Traffic workbook has duplicate normalized column names")
    frame = frame.dropna(how="all").copy()
    frame["Observation_Station_ID"] = frame["Observation_Station_ID"].astype("string").str.strip()
    station_ids = frame["Observation_Station_ID"]
    if (station_ids.isna() | station_ids.str.len().lt(4)).any():
        raise ValueError("Traffic station IDs must include a nonempty four-character route prefix")
    for name in required:
        if name == "Observation_Station_ID":
            continue
        frame[name] = pd.to_numeric(frame[name], errors="coerce")
        if not frame[name].map(lambda value: pd.notna(value) and math.isfinite(value)).all():
            raise ValueError("Traffic workbook requires finite numeric values in " + name)
        if name == "Year" and ((frame[name] <= 0) | (frame[name] % 1 != 0)).any():
            raise ValueError("Traffic Year must be a positive integer")
        if name.endswith("_Flow") and (frame[name] < 0).any():
            raise ValueError("Traffic counts must be nonnegative in " + name)

    # Repeated exports do not add observations; incompatible station/year rows
    # cannot be resolved by the order in which Excel happens to store them.
    frame = frame.drop_duplicates(subset=list(required))
    keys = ["Observation_Station_ID", "Year"]
    if frame.duplicated(subset=keys, keep=False).any():
        raise ValueError("Conflicting traffic records for the same station and year")
    if (frame.groupby("Observation_Station_ID")["Station_Milestone"].nunique() > 1).any():
        raise ValueError("Traffic station milepost changes across years; select consistent records or distinguish relocated stations")
    return frame


def read_road_information(path):
    """Read the three-row road template or a flat table with named columns.

    Return Route_Number, Start_Milestone, End_Milestone and Number_of_Lanes.
    The route and mileposts are the primary road section, not duplicated-mainline fields.
    """
    import pandas as pd

    raw = pd.read_excel(path, sheet_name=0, header=None, dtype=object)
    if raw.empty:
        raise ValueError("Road information workbook has no header")
    keys = [[_column_key(value) for value in row] for row in raw.iloc[:3].values]
    aliases = {
        "Route_Number": {"route_number"},
        "Start_Milestone": {"start_milestone", "section_start_milepost", "starting_milepost"},
        "End_Milestone": {"end_milestone", "section_end_milepost", "ending_milepost"},
        "Number_of_Lanes": {"number_of_lanes"},
    }
    positions = {}
    for name, alternatives in aliases.items():
        for index, key in enumerate(keys[0]):
            if key in alternatives:
                positions[name] = index
                break
    if len(positions) == len(aliases):
        header_rows = 1
    else:
        if len(keys) < 3 or "route_number" not in keys[0]:
            raise ValueError("Road information requires the supplied three-row header or named flat columns")
        positions = {"Route_Number": keys[0].index("route_number")}
        for name in ("Start_Milestone", "End_Milestone", "Number_of_Lanes"):
            matches = [index for index, key in enumerate(keys[1]) if key in aliases[name]]
            if not matches:
                raise ValueError("Road information workbook is missing " + name)
            positions[name] = matches[0]
        header_rows = 3
    result = raw.iloc[header_rows:, list(positions.values())].copy()
    result.columns = list(positions)
    result = result.dropna(how="all").reset_index(drop=True)
    result["Route_Number"] = result["Route_Number"].astype("string").str.strip()
    for column in ("Start_Milestone", "End_Milestone", "Number_of_Lanes"):
        result[column] = pd.to_numeric(result[column], errors="coerce")
    return result


def read_distress_mapping(path):
    """Return case-insensitive distress keys and every mapped applicability label.

    The supplied workbook has no header: its first row is a mapping record.
    """
    import pandas as pd

    frame = pd.read_excel(path, sheet_name=0, header=None)
    mapping = {}
    for row in frame.itertuples(index=False, name=None):
        if not row or pd.isna(row[0]) or not str(row[0]).strip():
            continue
        key = str(row[0]).strip().casefold()
        labels = tuple(str(value).strip() for value in row[1:]
                       if pd.notna(value) and str(value).strip())
        if not labels:
            raise ValueError("Distress mapping has no applicability labels for " + str(row[0]))
        mapping[key] = tuple(dict.fromkeys(mapping.get(key, ()) + labels))
    return mapping


def lookup_milepost_coordinates(frame, milepost, route, project=None):
    """Resolve one geographic point within its road and optional project source.

    Exported source IDs are '<project>_<road>' or '<road>'. Older tables without
    source IDs must have a unique coordinate pair at the requested milepost.
    """
    import pandas as pd

    required = {"Kilometer", "longitude", "latitude"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError("Milepost table is missing columns: " + ", ".join(sorted(missing)))
    kilometer = float(milepost)
    if not math.isfinite(kilometer):
        raise ValueError("Requested milepost must be finite")
    candidates = frame[pd.to_numeric(frame["Kilometer"], errors="coerce") == kilometer]
    if "source" in candidates:
        sources = candidates["source"].astype("string").str.strip().str.casefold()
        road = str(route).strip().casefold()
        project_source = f"{project}_{road}".casefold() if project is not None else None
        if project_source is not None and sources.eq(project_source).any():
            candidates = candidates[sources.eq(project_source)]
        elif sources.eq(road).any():
            candidates = candidates[sources.eq(road)]
        elif project is None:
            candidates = candidates[sources.str.endswith("_" + road, na=False)]
        else:
            candidates = candidates.iloc[:0]
    if candidates.empty:
        raise ValueError(f"No milepost coordinates for route {route!r}, project {project!r}, km {milepost}")
    points = candidates[["longitude", "latitude"]].apply(pd.to_numeric, errors="coerce")
    if not all(math.isfinite(float(value)) for value in points.to_numpy().flat):
        raise ValueError(f"Invalid milepost coordinates for route {route!r}, km {milepost}")
    if not (points["longitude"].between(-180, 180).all() and points["latitude"].between(-90, 90).all()):
        raise ValueError(f"Milepost longitude/latitude is outside geographic bounds for route {route!r}, km {milepost}")
    distinct = points.drop_duplicates()
    if len(distinct) != 1:
        raise ValueError(f"Ambiguous milepost coordinates for route {route!r}, project {project!r}, km {milepost}")
    return tuple(float(value) for value in distinct.iloc[0])
