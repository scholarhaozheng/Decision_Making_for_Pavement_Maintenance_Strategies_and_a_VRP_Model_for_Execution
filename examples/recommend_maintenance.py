"""Compare synthetic distress inputs using the maintenance-rule module."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decision_tree_MR import maintenance_options


def main():
    cases = [
        ("Surface weathering", "Mottled Surface"),
        ("Skid resistance loss", "Skid Resistance Loss"),
        ("Combined distress", ("Skid Resistance Loss", "Pavement Seepage")),
    ]
    print("Synthetic inputs: PCI=95, RQI=90, RDI=95, SRI=90; Highway; Light traffic")
    for label, distress in cases:
        options = maintenance_options(95, 90, 95, 90, "Highway", "Light", distress)
        print("\n" + label)
        for technique, scores, cost in options:
            name = technique[0] if isinstance(technique, tuple) else technique
            print(f"  {name}: score={sum(scores)}/3; cost={cost:g}")


if __name__ == "__main__":
    main()
