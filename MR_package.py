"""Run one configured pavement-data preparation stage."""

import argparse
import os
from pathlib import Path
import runpy
import sys


STAGES = {
    "milestones": "interpolate_milestones.py",
    "missions": "processing_mission_data.py",
    "recommendations": "processing_mission_data_and_decision_tree.py",
    "topology": "get_topology_batch_dict.py",
    "task-topology": "generating_topology.py",
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=STAGES)
    parser.add_argument(
        "--prepare-only", action="store_true",
        help="write recommendation task locations before the topology stage",
    )
    parser.add_argument("--left-orientation", choices=("forward", "reverse"),
                        help="explicit milepost direction for left-side tasks")
    parser.add_argument("--include-processing-time", action="store_true",
                        help="include destination-task service in task-topology arc times")
    args = parser.parse_args(argv)
    if args.prepare_only and args.stage != "recommendations":
        parser.error("--prepare-only applies to recommendations")
    if args.left_orientation and args.stage not in {"recommendations", "task-topology"}:
        parser.error("--left-orientation applies to recommendations or task-topology")
    if args.include_processing_time and args.stage != "task-topology":
        parser.error("--include-processing-time applies to task-topology")
    root = Path(__file__).resolve().parent
    script = root / STAGES[args.stage]
    previous_directory, previous_argv = Path.cwd(), sys.argv
    try:
        os.chdir(root)
        sys.argv = [str(script)] + (["--prepare-only"] if args.prepare_only else [])
        if args.left_orientation:
            sys.argv += ["--left-orientation", args.left_orientation]
        if args.include_processing_time:
            sys.argv += ["--include-processing-time"]
        runpy.run_path(str(script), run_name="__main__")
    finally:
        os.chdir(previous_directory)
        sys.argv = previous_argv


if __name__ == "__main__":
    main()
