"""Spec: demo-reset must refuse unowned paths and corrupt backups before deletion."""

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import snapshot


class SnapshotSafety(unittest.TestCase):
    def test_capture_refuses_nested_junction_without_copying_external_content(self):
        with tempfile.TemporaryDirectory(prefix="dmw-demo-guard-") as temporary:
            root = Path(temporary)
            ready, external = root / "ready", root / "external"
            ready.mkdir()
            external.mkdir()
            (external / "private.txt").write_text("another owner's content")
            link = ready / "nested"
            subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "New-Item -ItemType Junction -Path $env:DMW_DEMO_TEST_LINK "
                    "-Target $env:DMW_DEMO_TEST_TARGET | Out-Null",
                ],
                env=dict(
                    os.environ, DMW_DEMO_TEST_LINK=str(link), DMW_DEMO_TEST_TARGET=str(external)
                ),
                check=True,
            )
            try:
                with self.assertRaises(ValueError):
                    snapshot.archive_folder(ready, root / "backup.tar.gz")
                self.assertFalse((root / "backup.tar.gz").exists())
            finally:
                link.rmdir()

    def test_reset_removes_read_only_git_objects_inside_owned_tree(self):
        with tempfile.TemporaryDirectory(prefix="dmw-demo-guard-") as temporary:
            root = Path(temporary)
            ready = root / "ready"
            ready.mkdir()
            packed = ready / "object.idx"
            packed.write_text("fictional Git pack index")
            packed.chmod(stat.S_IREAD)
            with patch.multiple(snapshot, CONTROL=root, DEMO=ready, RS_CONFIG=root / "rs"):
                snapshot.remove_owned_tree(ready)
            self.assertFalse(ready.exists())

    def test_linked_ready_folder_does_not_delete_its_external_target(self):
        with tempfile.TemporaryDirectory(prefix="dmw-demo-guard-") as temporary:
            root = Path(temporary)
            control, external = root / "control", root / "external"
            control.mkdir()
            external.mkdir()
            (external / "keep.txt").write_text("another owner")
            link = control / "ready"
            subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "New-Item -ItemType Junction -Path $env:DMW_DEMO_TEST_LINK "
                    "-Target $env:DMW_DEMO_TEST_TARGET | Out-Null",
                ],
                env=dict(
                    os.environ, DMW_DEMO_TEST_LINK=str(link), DMW_DEMO_TEST_TARGET=str(external)
                ),
                check=True,
            )
            try:
                with patch.multiple(snapshot, CONTROL=control, DEMO=link, RS_CONFIG=root / "rs"):
                    with self.assertRaises(ValueError):
                        snapshot.remove_owned_tree(link)
                self.assertTrue((external / "keep.txt").exists())
            finally:
                if link.exists():
                    link.rmdir()

    def test_corrupt_snapshot_is_refused_even_with_python_optimization(self):
        with tempfile.TemporaryDirectory(prefix="dmw-demo-guard-") as temporary:
            folder = Path(temporary)
            names = {"host.tar.gz", "researchspace-config.tar.gz", "mongo.archive.gz"}
            names |= {name + ".tar.gz" for name in snapshot.VOLUMES}
            manifest = {
                "format": "dmw-demo-snapshot/1",
                "root": str(snapshot.DEMO),
                "database": snapshot.DATABASE,
                "volumes": list(snapshot.VOLUMES),
                "sha256": {name: "0" * 64 for name in names},
            }
            for name in names:
                (folder / name).write_bytes(b"corrupt backup")
            (folder / "manifest.json").write_text(json.dumps(manifest))
            script = (
                "import snapshot;from pathlib import Path;import sys;"
                "snapshot.SNAPSHOT=Path(sys.argv[1]);snapshot.check_snapshot()"
            )
            result = subprocess.run(
                [sys.executable, "-O", "-c", script, str(folder)],
                cwd=Path(__file__).parent,
                capture_output=True,
            )
            self.assertNotEqual(
                result.returncode, 0, "Corrupt archive passed verification under -O"
            )


if __name__ == "__main__":
    unittest.main()
