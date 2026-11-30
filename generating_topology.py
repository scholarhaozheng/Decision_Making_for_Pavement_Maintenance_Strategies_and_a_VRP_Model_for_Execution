"""Export task travel times from prepared endpoint distances and task records."""

import argparse
from pathlib import Path
import pickle

from task_topology import assemble_task_topology


def main(directory=None, *, include_processing_time=False, left_orientation=None):
    import pandas as pd

    root = Path(directory) if directory is not None else Path(__file__).resolve().parent
    with (root / "pkl" / "coords_dict.pkl").open("rb") as stream:
        coordinates = pickle.load(stream)
    with (root / "pkl" / "MR_info.pkl").open("rb") as stream:
        tasks = pickle.load(stream)
    with (root / "pkl" / "topology_dict.pkl").open("rb") as stream:
        distances = pickle.load(stream)
    topology, task_coordinates = assemble_task_topology(
        tasks, distances, coordinates, include_processing_time=include_processing_time,
        left_orientation=left_orientation,
    )
    with (root / "pkl" / "topology_MR_data.pkl").open("wb") as stream:
        pickle.dump(topology, stream)
    with (root / "pkl" / "MR_coords_dict.pkl").open("wb") as stream:
        pickle.dump(task_coordinates, stream)
    label = "Travel and service time (hours)" if include_processing_time else "Travel time (hours)"
    table = pd.DataFrame(list(topology.items()), columns=["Node Pair", label])
    (root / "xlsx").mkdir(exist_ok=True)
    table.to_excel(root / "xlsx" / "topology_MR_data.xlsx", index=False)
    return topology


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-processing-time", action="store_true")
    parser.add_argument("--left-orientation", choices=("forward", "reverse"))
    options = parser.parse_args()
    main(include_processing_time=options.include_processing_time,
         left_orientation=options.left_orientation)
