"""Spec: the demo server builds its app through the server's one owner, with the DMW library.

Run with the server's environment: server/.venv/Scripts/python -m unittest discover -s scripts/demo -p "test_server_library.py"
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import server
from dmw import entry_point
from dmw.seeding.dmw_library import ShippedDmwLibrary

SHIPPED = Path(__file__).resolve().parents[2] / "server" / "seed" / "library"


class DemoServerLibrary(unittest.TestCase):
    def test_the_demo_app_installs_the_shipped_dmw_library(self):
        built = {}

        def create_app(settings, *, dmw_library=None):
            built["library"] = dmw_library
            return object()

        with tempfile.TemporaryDirectory(prefix="dmw-demo-library-") as temporary:
            root = Path(temporary)
            (root / "dmw.local.toml").write_text("", encoding="utf-8")
            with patch.object(entry_point, "create_app", create_app):
                server.application(root)

        library = built["library"]
        self.assertIsInstance(library, entry_point.InProcessDmwLibrary)
        self.assertEqual(library.declaring_item, ShippedDmwLibrary.read(SHIPPED).declaring_item)


if __name__ == "__main__":
    unittest.main()
