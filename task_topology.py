"""Assemble directed task connections from explicit entry and exit endpoints."""

import math


def group_lane_count(sections):
    """Require one lane count for a grouped maintenance record."""
    counts = {float(section["line_num"]) for section in sections}
    if not counts:
        raise ValueError("Maintenance group contains no sections")
    if any(not math.isfinite(count) or count <= 0 or not count.is_integer() or int(count) % 2
           for count in counts):
        raise ValueError("Number of lanes must be a positive even integer")
    if len(counts) != 1:
        raise ValueError("Maintenance group spans different lane counts; split it into uniform groups")
    return int(next(iter(counts)))


def expand_lane_tasks(records):
    """Create one service entity per lane pair, retaining each group's attributes."""
    tasks = {}
    for record in records:
        lanes = float(record["line_num"])
        if not math.isfinite(lanes) or lanes <= 0 or not lanes.is_integer() or int(lanes) % 2:
            raise ValueError("Number of lanes must be a positive even integer")
        for lane_pair in range(1, int(lanes) // 2 + 1):
            tasks[len(tasks) + 1] = {**record, "lane_pair_index": lane_pair}
    return tasks


def task_endpoints(task, left_orientation=None):
    explicit = ("entry_point_index" in task, "exit_point_index" in task)
    if any(explicit):
        if not all(explicit):
            raise ValueError("Both entry_point_index and exit_point_index are required")
        return task["entry_point_index"], task["exit_point_index"]
    orientation = task.get("orientation")
    if not orientation:
        if task["left_or_right"] == "right":
            orientation = "forward"
        elif task["left_or_right"] == "left":
            orientation = left_orientation
    if orientation == "forward":
        return task["ori_point_index"], task["des_point_index"]
    if orientation == "reverse":
        return task["des_point_index"], task["ori_point_index"]
    raise ValueError("Task direction is unspecified: supply entry/exit endpoints or orientation='forward'/'reverse'; left-side direction is not inferred")


def travel_time_hours(distances, origin, destination, speed_kmh=60):
    if not math.isfinite(speed_kmh) or speed_kmh <= 0:
        raise ValueError("Travel speed must be finite and positive")
    if origin == destination:
        return 0.0
    key = (origin, destination)
    if key not in distances:
        raise KeyError(f"Missing directed road distance {origin} -> {destination}")
    distance = float(distances[key])
    if not math.isfinite(distance) or distance < 0:
        raise ValueError(f"No finite nonnegative road distance for {origin} -> {destination}")
    return distance / 1000 / speed_kmh


def assemble_task_topology(tasks, distances, coordinates, *, include_processing_time=False,
                           left_orientation=None, speed_kmh=60):
    """Return time-in-hours arcs and entry coordinates; depot ID is zero.

    A task's explicit endpoint IDs take precedence over its orientation. Right-side
    records retain ori-to-des order. Left-side records need a supplied direction.
    When included, service time is added once on entry to the destination task.
    """
    if 0 in tasks:
        raise ValueError("Task ID zero is reserved for the depot")
    endpoints = {key: task_endpoints(task, left_orientation) for key, task in tasks.items()}
    task_coordinates = {0: coordinates[0]}
    service = {}
    for key, task in tasks.items():
        service[key] = float(task["processing_time"]) if include_processing_time else 0.0
        if not math.isfinite(service[key]) or service[key] < 0:
            raise ValueError(f"Task {key} has an invalid processing time")
        task_coordinates[key] = coordinates[endpoints[key][0]]
    topology = {}
    for key, (entry, exit_) in endpoints.items():
        topology[(0, key)] = travel_time_hours(distances, 0, entry, speed_kmh) + service[key]
        topology[(key, 0)] = travel_time_hours(distances, exit_, 0, speed_kmh)
        for next_key, (next_entry, _) in endpoints.items():
            if key != next_key:
                topology[(key, next_key)] = travel_time_hours(distances, exit_, next_entry, speed_kmh) + service[next_key]
    return topology, task_coordinates
