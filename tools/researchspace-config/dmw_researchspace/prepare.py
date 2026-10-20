"""Prepare runtime overrides without inventing an editable type list."""

import shutil
import sys
from pathlib import Path


def prepare(output: Path) -> None:
    templates = output / "data/templates"
    templates.mkdir(parents=True, exist_ok=True)
    (output / "config").mkdir(exist_ok=True)
    ui = output / "config/ui.prop"
    if not ui.exists():
        ui.write_text(
            "preferredLabels = <http://www.w3.org/2000/01/rdf-schema#label>,"
            "<http://www.w3.org/2004/02/skos/core#prefLabel>,"
            "<http://purl.org/dc/terms/title>\n",
            encoding="utf-8",
        )
    for app in (Path(__file__).parent / "search").iterdir():
        if app.is_dir():
            shutil.copytree(app, output, dirs_exist_ok=True)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
