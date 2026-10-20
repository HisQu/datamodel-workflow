import json
import subprocess
import sys
from pathlib import Path

import pytest
from rdflib import Dataset, URIRef

from dmw_researchspace.generate import BASE, CONFIG, generate, identifier
from dmw_researchspace.prepare import prepare

FIXTURES = Path(__file__).parent / "fixtures"
PERSON = "http://127.0.0.1:8000/id/fictional/Person"


def test_model_terms_are_read_only_and_forms_are_explicit(tmp_path: Path) -> None:
    generate(
        FIXTURES / "model.trig",
        FIXTURES / "types.toml",
        tmp_path,
        ["http://127.0.0.1:8000/id/fictional/model"],
    )
    data = Dataset()
    data.parse(tmp_path / "configurations.trig", format="trig")
    forms = list(data.quads((None, CONFIG.resource_form, None, None)))
    assert len(forms) == 2
    assert any(str(s) == BASE + "config/" + identifier(PERSON) for s, _, _, _ in forms)
    templates = list((tmp_path / "data/templates").glob("*.html"))
    model_pages = [p for p in templates if "8000" in p.name and not p.name.startswith("Template")]
    assert len(model_pages) == 3
    for page in model_pages:
        assert "semantic-form" not in page.read_text(encoding="utf-8")
        assert "Open in DMW" in page.read_text(encoding="utf-8")
        assert "http://127.0.0.1:8000/id/fictional/model" in page.read_text(encoding="utf-8")
    assert "terms/title" in (tmp_path / "config/ui.prop").read_text()
    assert len(list((tmp_path / "data/templates").glob("*forms*.html"))) >= 2
    assert URIRef(PERSON) not in {s for s, _, _, _ in forms}
    person_form = next(path for path in templates if "forms%2F" + identifier(PERSON) in path.name)
    form = person_form.read_text(encoding="utf-8")
    assert "Name" in form
    assert "http://127.0.0.1:8000/id/fictional/name" in form
    assert "http://www.w3.org/2001/XMLSchema#string" in form


def test_only_explicit_model_graphs_are_read(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="absent or empty"):
        generate(FIXTURES / "model.trig", FIXTURES / "types.toml", tmp_path, ["urn:absent"])
    config = tmp_path / "types.toml"
    config.write_text('editable_types = ["urn:absent"]\nlabel_predicates = ["urn:label"]')
    with pytest.raises(ValueError, match="must be a class"):
        generate(
            FIXTURES / "model.trig",
            config,
            tmp_path / "out",
            ["http://127.0.0.1:8000/id/fictional/model"],
        )


def test_every_pinned_search_override_is_shipped(tmp_path: Path) -> None:
    prepare(tmp_path)
    root = Path(__file__).parents[1] / "dmw_researchspace/search"
    manifest = json.loads((root / "manifest.json").read_text())
    assert sum(item["queries"] for item in manifest) == 30
    assert len(manifest) == 22
    for item in manifest:
        text = (root / item["source"]).read_text(encoding="utf-8")
        assert "bds:search" not in text
        assert "builtin-functions/contains-word" in text


def test_reconfiguration_removes_old_forms_and_is_deterministic(tmp_path: Path) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    for output in (first, second):
        generate(
            FIXTURES / "model.trig",
            FIXTURES / "types.toml",
            output,
            ["http://127.0.0.1:8000/id/fictional/model"],
        )
    assert (first / "configurations.trig").read_bytes() == (
        second / "configurations.trig"
    ).read_bytes()
    config = tmp_path / "none.toml"
    config.write_text('editable_types = []\nlabel_predicates = ["urn:label"]')
    generate(FIXTURES / "model.trig", config, first, ["http://127.0.0.1:8000/id/fictional/model"])
    assert not list((first / "data/templates").glob("*dmw%2Fforms*.html"))


def test_reviewed_entrypoint_keeps_files_in_host_derived_data(tmp_path: Path) -> None:
    sdk = tmp_path / "dmw_tool_sdk.py"
    result = tmp_path / "result.json"
    sdk.write_text(f"""
from pathlib import Path
import json
def read_request():
    return {{"inputs": {{"model_graphs": "http://127.0.0.1:8000/id/fictional/model"}}}}
def input_file(name):
    return Path({str(FIXTURES)!r}) / ("model.trig" if name == "release" else "types.toml")
def output_folder(name):
    return Path({str(tmp_path / "generated")!r})
def derived_data(digest):
    return Path({str(tmp_path / "derived")!r}) / digest.removeprefix("sha256:")
def write_result(value):
    Path({str(result)!r}).write_text(json.dumps(value))
""")
    wrapper = Path(__file__).parents[1] / "reviewed-tool.py"
    assert wrapper.read_bytes().startswith(b"# /// dmw-tool\n")
    subprocess.run(  # noqa: S603 - fixed entrypoint and fictional SDK
        [
            sys.executable,
            "-c",
            f"import sys,runpy; sys.path.insert(0,{str(tmp_path)!r}); "
            f"runpy.run_path({str(wrapper)!r}, run_name='__main__')",
        ],
        check=True,
    )
    configuration = json.loads(result.read_text())["configuration"]
    assert configuration["kind"] == "researchspace_config/1"
    assert len(configuration["manifest"]["files"]) > 25
    assert len(list((tmp_path / "derived").iterdir())) == 1
