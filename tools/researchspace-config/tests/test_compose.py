"""Several projects in one ResearchSpace (K-13): own IRIs per project, composed into one
app, shared resources refused by name, and a project switched off leaves nothing behind."""

import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import pytest
from rdflib import Dataset, URIRef

from dmw_researchspace.compose import CONFLICT_EXIT, SharedResourcesError, compose
from dmw_researchspace.finder import APP_BASE
from dmw_researchspace.generate import generate

FIXTURES = Path(__file__).parent / "fixtures"
EX = "http://127.0.0.1:8000/id/fictional/"
OTHER = "http://127.0.0.1:8000/id/other/"


def other_release(tmp_path: Path) -> Path:
    path = tmp_path / "other.trig"
    path.write_text(
        f"""<{OTHER}publication/v1> {{
 <{OTHER}publication/v1> <http://purl.org/dc/terms/hasPart> <{OTHER}model> .
}}
<{OTHER}model> {{
 <{OTHER}Charter> a <http://www.w3.org/2002/07/owl#Class> ;
   <http://www.w3.org/2000/01/rdf-schema#label> "Fictional charter" .
}}
""",
        encoding="utf-8",
    )
    return path


def fictional_release(tmp_path: Path) -> Path:
    path = tmp_path / "release.trig"
    path.write_text((FIXTURES / "model.trig").read_text(), encoding="utf-8")
    return path


def shapes_turtle(tmp_path: Path) -> Path:
    shapes = Dataset()
    shapes.parse(FIXTURES / "shapes.trig", format="trig")
    path = tmp_path / "shapes.ttl"
    path.write_text(shapes.graph(URIRef(EX + "shapes")).serialize(format="turtle"))
    return path


def project(tmp_path: Path, key: str) -> Path:
    output = tmp_path / key
    if key == "rg":
        generate(
            fictional_release(tmp_path),
            FIXTURES / "types.toml",
            output,
            [EX + "model"],
            EX + "publication/v1",
            project_key=key,
            shapes_files=[(EX + "shapes", shapes_turtle(tmp_path))],
        )
    else:
        generate(
            other_release(tmp_path),
            FIXTURES / "types.toml",
            output,
            [OTHER + "model"],
            OTHER + "publication/v1",
            project_key=key,
        )
    return output


def templates(folder: Path) -> set[str]:
    return {path.name for path in (folder / "data/templates").iterdir()}


def test_a_project_key_gives_own_search_forms_and_configurations(tmp_path: Path) -> None:
    folder = project(tmp_path, "rg")
    base = APP_BASE + "projects/rg/"
    assert quote(base + "Finder", safe="") + ".html" in templates(folder)
    assert quote(APP_BASE + "Finder", safe="") + ".html" not in templates(folder)
    model_page = (folder / "data/templates" / (quote(EX + "Person", safe="") + ".html")).read_text()
    assert quote(base + "Finder", safe="") in model_page  # sol round 1, S5
    forms = [name for name in templates(folder) if name.startswith(quote(base + "forms/", safe=""))]
    assert forms, "the supplied shapes file gives forms"
    configurations = Dataset()
    configurations.parse(folder / "configurations.trig", format="trig")
    assert all(
        str(graph.identifier).startswith(base) for graph in configurations.graphs() if len(graph)
    )
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["shapes_graphs"] == [EX + "shapes"]


def test_two_projects_compose_into_one_app_and_off_removes_one(tmp_path: Path) -> None:
    rg, other = project(tmp_path, "rg"), project(tmp_path, "other")
    runtime = tmp_path / "runtime"
    (runtime / "data/templates").mkdir(parents=True)
    (runtime / "data/templates/search-override.html").write_text("kept")
    both = compose([rg, other], runtime)
    assert templates(runtime) == templates(rg) | templates(other) | {"search-override.html"}
    assert [p["key"] for p in both["projects"]] == ["other", "rg"]
    assert both["removed_configuration_graphs"] == []
    ui = (runtime / "config/ui.prop").read_text()
    assert "rdf-schema#label" in ui and "preferredLanguages = en" in ui
    assert compose([rg, other], runtime)["configuration_digest"] == both["configuration_digest"]

    only = compose([other], runtime)
    assert templates(runtime) == templates(other) | {"search-override.html"}
    removed = set(only["removed_configuration_graphs"])
    # Sol round 1, S2: composing is not applying; a failed install must not forget them.
    assert set(compose([other], runtime)["removed_configuration_graphs"]) == removed
    assert removed
    assert all(g.startswith(APP_BASE + "projects/rg/") for g in removed)
    install = json.loads((runtime / "install/graphs.json").read_text())
    assert set(install["remove"]) == removed
    assert {entry["graph"] for entry in install["install"]} == set(only["configuration_graphs"])
    first = install["install"][0]
    nt = (runtime / "install" / first["file"]).read_text()
    assert nt and all(line.endswith(" .") for line in nt.splitlines() if line)


def test_shared_resources_are_refused_by_name_and_nothing_is_written(tmp_path: Path) -> None:
    first = project(tmp_path, "rg")
    second = tmp_path / "second"
    generate(
        fictional_release(tmp_path),
        FIXTURES / "types.toml",
        second,
        [EX + "model"],
        EX + "publication/v1",
        project_key="second",
    )
    runtime = tmp_path / "runtime"
    with pytest.raises(SharedResourcesError) as refused:
        compose([first, second], runtime)
    assert "Template:" + EX + "Person" in refused.value.resources
    assert refused.value.projects == ["rg", "second"]
    assert not runtime.exists()
    run = subprocess.run(  # noqa: S603 - fixed module and temporary folders
        [
            sys.executable,
            "-m",
            "dmw_researchspace.compose",
            "--output",
            str(runtime),
            str(first),
            str(second),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == CONFLICT_EXIT
    assert json.loads(run.stdout)["projects"] == ["rg", "second"]


def test_unsafe_project_keys_are_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="project key"):
        generate(
            fictional_release(tmp_path),
            FIXTURES / "types.toml",
            tmp_path / "out",
            [EX + "model"],
            EX + "publication/v1",
            project_key="../x",
        )
