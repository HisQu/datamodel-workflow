"""Keep reusable domain APIs independent of the application and its adapters."""

from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("module,forbidden", [
    ("rdf", ("validation", "datamodel_snapshots", "projects.config")),
    ("datamodel_snapshots", ("validation", "projects.config")),
    ("validation", ("projects.config",)),
    ("knowledge", ("validation", "projects.config")),
    ("corpus.imports.inputs", ("projects.config",)),
    ("publishing", ("publishing.github", "publishing.operations", "publishing.preparation")),
    ("extraction.candidate", ("application_settings", "runtime")),
    ("generation.examples", ("threads.acceptance", "threads.repository", "runtime")),
    ("generation.prompts", ("threads.acceptance", "threads.repository", "runtime")),
    ("generation.context", ("threads.acceptance", "threads.repository", "runtime")),
    ("generation.engine", ("threads.acceptance", "threads.repository", "runtime")),
    ("generation.modelling", ("threads.acceptance", "threads.repository", "runtime")),
    ("assertion_provenance", ("threads.acceptance", "threads.repository", "application_settings", "runtime", "projects.config")),
])
def test_domain_api_imports_without_application_or_storage(module, forbidden):
    # A fresh process catches eager imports that a shared pytest process can hide.
    script = """
import importlib.abc
import importlib
import sys

sys.path.insert(0, 'src')
if MODULE in {'generation.context', 'generation.engine', 'generation.modelling', 'assertion_provenance'}:
    # GTA eagerly imports dotenv; load that dependency before guarding domain imports.
    import gta
class RejectAdapters(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'fastapi', 'pymongo', 'MongoDBAPI', 'dotenv'}:
            raise AssertionError('Domain API imported an application adapter: ' + fullname)
sys.meta_path.insert(0, RejectAdapters())
importlib.import_module('datamodel_workflow.' + MODULE)
for name in FORBIDDEN:
    prefix = 'datamodel_workflow.' + name
    assert not any(key == prefix or key.startswith(prefix + '.') for key in sys.modules), prefix
"""
    script = "MODULE = " + repr(module) + "\nFORBIDDEN = " + repr(forbidden) + "\n" + script
    result = subprocess.run(
        [sys.executable, "-c", script], cwd=ROOT, capture_output=True,
        text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
