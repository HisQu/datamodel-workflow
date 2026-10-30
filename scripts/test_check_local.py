"""Spec: the cleanup brief requires warning-only, read-only local hygiene checks."""

# The brief explicitly requires stdlib unittest.
# ruff: noqa: PT009
import datetime as dt
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import check_local


class LocalHygieneTest(unittest.TestCase):
    def test_lists_unowned_expired_and_old_temp_without_deleting(self) -> None:
        now = dt.datetime(2026, 10, 25, tzinfo=dt.UTC)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            local = root / ".local"
            local.mkdir()
            for name in ("unowned", "expired", "current", "invalid"):
                (local / name).mkdir()
                (local / name / "fixture.txt").write_text("fictional")
            for name, expires in (("expired", "2026-10-24"), ("current", "2026-10-26")):
                (local / name / ".owner.toml").write_text(
                    f'owner = "fictional"\npurpose = "test"\ncreated = 2026-10-20\n'
                    f"expires = {expires}\nkeep = true\n"
                )
            (local / "invalid" / ".owner.toml").write_text('keep = "yes"')
            temp = root / "temp"
            temp.mkdir()
            for name, days in (
                ("dmw-old", 3),
                ("dmw-boundary", 2),
                ("dmw-new", 1),
                ("other-old", 3),
            ):
                entry = temp / name
                entry.write_text("fictional")
                timestamp = now.timestamp() - days * 86400
                os.utime(entry, (timestamp, timestamp))
            before = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
            findings = check_local.folder_findings([local], temp, now)
            names = [Path(item.name).name for item in findings]
            self.assertEqual(names, ["expired", "invalid", "unowned", "dmw-old"])
            self.assertTrue(
                all((item.size or 0) >= 9 and item.age_days >= 0 for item in findings)
            )
            self.assertEqual(before, sorted(str(p.relative_to(root)) for p in root.rglob("*")))

    def test_docker_unavailable_only_warns(self) -> None:
        with (
            patch.object(check_local, "folder_findings", return_value=[]),
            patch.object(check_local, "docker", side_effect=FileNotFoundError),
            patch("builtins.print") as output,
        ):
            self.assertEqual(check_local.main(), 0)
        self.assertIn("Docker inspection unavailable", str(output.call_args_list))

    def test_only_stopped_labelled_containers_and_dangling_labelled_volumes_are_listed(
        self,
    ) -> None:
        now = dt.datetime(2026, 10, 25, tzinfo=dt.UTC)
        responses = [
            '{"State":"running","Names":"active"}\n'
            '{"State":"exited","Names":"stopped","ID":"fictional","Size":"9B"}',
            "2026-10-22T00:00:00Z",
            "fictional-volume",
            "2026-10-24T00:00:00Z",
        ]
        with patch.object(check_local, "docker", side_effect=responses) as docker:
            findings = check_local.docker_findings(now)
        self.assertEqual(
            [(item.name, item.age_days) for item in findings],
            [("stopped", 3), ("fictional-volume", 1)],
        )
        self.assertIn("label=dmw.owner", docker.call_args_list[0].args)
        self.assertIn("dangling=true", docker.call_args_list[2].args)
        self.assertIn("label=dmw.owner", docker.call_args_list[2].args)


if __name__ == "__main__":
    unittest.main()
