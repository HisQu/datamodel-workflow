"""Pure export serialization/configuration never initialize adapters."""

from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    "module",
    ["export.config", "export.serialization", "export.projection", "http_response"],
)
def test_export_functional_boundaries(module):
    script = """
import gta
import importlib
import importlib.abc
import sys
sys.path.insert(0, 'src')
class RejectAdapters(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'fastapi', 'pymongo', 'MongoDBAPI', 'requests', 'dotenv'}:
            raise AssertionError('Pure export API imported adapter: ' + fullname)
sys.meta_path.insert(0, RejectAdapters())
importlib.import_module('datamodel_workflow.' + MODULE)
for name in ('runtime', 'application_settings', 'threads.repository', 'threads.acceptance', 'projects.config'):
    prefix = 'datamodel_workflow.' + name
    assert not any(key == prefix or key.startswith(prefix + '.') for key in sys.modules), prefix
"""
    result = subprocess.run(
        [sys.executable, "-c", "MODULE=" + repr(module) + "\n" + script],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
