"""Embed the homepage's local CSS and JavaScript without build dependencies."""

import argparse
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check without writing")
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent
    page = directory / "index.html"
    original = page.read_text(encoding="utf-8")
    rendered = original
    for tag, identifier, filename in (
        ("style", "page-styles", "styles.css"),
        ("script", "page-script", "app.js"),
    ):
        source = (directory / filename).read_text(encoding="utf-8").rstrip()
        if f"</{tag}" in source.lower():
            raise SystemExit(f"Unexpected closing {tag} tag in {filename}")
        pattern = rf'<{tag} id="{identifier}">.*?</{tag}>'
        rendered, count = re.subn(
            pattern, lambda _: f'<{tag} id="{identifier}">\n{source}\n</{tag}>',
            rendered, flags=re.DOTALL,
        )
        if count != 1:
            raise SystemExit(f"Expected one {identifier} block in index.html")
    if args.check:
        if rendered != original:
            raise SystemExit("Homepage assets are out of sync. Run python docs/build.py.")
        print("Homepage assets are in sync.")
    elif rendered != original:
        page.write_text(rendered, encoding="utf-8", newline="\n")
        print("Updated index.html.")


if __name__ == "__main__":
    main()
