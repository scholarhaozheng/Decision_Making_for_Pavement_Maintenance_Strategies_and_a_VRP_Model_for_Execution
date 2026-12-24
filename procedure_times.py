"""Match a treatment to one procedure bundle and calculate its duration in hours."""

import math


_MICRO = 'Micro-surfacing (“Micro-surfacing”, “Micro-surfacing”)'
_MICRO_RUTS = 'Micro-surfacing (with wheel-rut filling before additional micro-surfacing sealing) (“Micro-surfacing”, “Micro-surfacing after filling wheel ruts, then sealing with micro-surfacing”)'
_COMPOSITE_MICRO = 'Composite Seal (chip seal or fiber seal with additional micro-surfacing overlay) (“Composite Seal”, “Chip seal or fiber seal with an additional micro-surfacing overlay”)'
_COMPOSITE_SLURRY = 'Composite Seal (chip seal with an additional slurry seal overlay) (“Composite Seal”, “Chip seal with an additional slurry seal overlay”)'

PROCEDURE_LABELS = {
    "Fog Sealing": "Fog Seal",
    "Stone-Fiber Sealing": "Chip Seal and Fiber Seal",
    "Slurry Sealing": "Slurry Seal",
    ("Micro-Surfacing", "Micro-Surfacing"): _MICRO,
    ("Micro-Surfacing", "Micro-Surfacing (fill ruts before sealing)"): _MICRO_RUTS,
    ("Composite Sealing", "Stone/Fiber Sealing plus Micro-Surfacing"): _COMPOSITE_MICRO,
    ("Composite Sealing", "Stone Sealing or Fiber Sealing plus Micro-Surfacing"): _COMPOSITE_MICRO,
    ("Composite Sealing", "Stone Sealing plus Slurry Sealing"): _COMPOSITE_SLURRY,
    "Ultra-Thin Overlay": "Ultra-Thin Overlay",
    "Thin Overlay": "Thin Overlay",
    "Overlay": "Overlay",
    "Sealing Overlay": "Seal Coat Overlay",
    "In-situ Thermal Regeneration": "In-situ Thermal Regeneration",
    "Structural Rehabilitation": "Structural Rehabilitation",
}

OPERATIONS = ("Paving", "Rolling", "Patching Potholes", "Spraying", "Spreading Crushed Stone",
              "Construction", "Milling", "Other Operations")


def _normalized(text):
    return " ".join(str(text).replace('“', '"').replace('”', '"').split()).casefold()


def procedure_time_hours(table, technique, distance_km, preprocessing):
    """Use the selected bundle's km/h rates, 2 h setup and specified pretreatment."""
    if technique not in PROCEDURE_LABELS:
        raise ValueError(f"No procedure mapping for treatment {technique!r}")
    columns = ["Treatment Methods", *OPERATIONS]
    missing = set(columns) - set(table.columns)
    if missing:
        raise ValueError("Missing procedure columns: " + ", ".join(sorted(missing)))
    expected = _normalized(PROCEDURE_LABELS[technique])
    matched = table[table["Treatment Methods"].map(_normalized) == expected]
    if len(matched) != 1:
        raise ValueError(f"Treatment {technique!r} must match exactly one procedure row; found {len(matched)}")
    distance_km = float(distance_km)
    if not math.isfinite(distance_km) or distance_km < 0:
        raise ValueError("Maintenance distance must be finite and nonnegative in kilometres")
    if preprocessing not in {"No preprocessing required", "Preprocessing optional", "Preprocessing needed"}:
        raise ValueError("A specified preprocessing requirement is needed to calculate task duration")
    speeds = [float(value) for value in matched.iloc[0][list(OPERATIONS)].dropna()]
    if not speeds or any(not math.isfinite(speed) or speed <= 0 for speed in speeds):
        raise ValueError(f"Treatment {technique!r} needs finite positive operation speeds in km/h")
    duration = 2 + sum(distance_km / speed for speed in speeds)
    if preprocessing != "No preprocessing required":
        duration += 2
    return duration
