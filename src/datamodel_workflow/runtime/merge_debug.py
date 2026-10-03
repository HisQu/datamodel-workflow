"""Persist the retained merge review's debug artifacts through its explicit port."""

import ntpath
import re
import uuid
from os import getcwd
from os.path import relpath
from pathlib import Path, PurePath

from datamodel_workflow.datamodel.merge.models import MergeDebugPaths


def _artifact_path(path: PurePath) -> str:
    """Keep relative paths on the current drive and usable paths across drives."""
    try:
        return relpath(path)
    except ValueError:
        path_drive = ntpath.splitdrive(str(path))[0]
        cwd_drive = ntpath.splitdrive(getcwd())[0]
        if (
            ntpath.isabs(str(path))
            and path_drive
            and path_drive.casefold() != cwd_drive.casefold()
        ):
            return str(path)
        raise


def _safe_filename_part(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    return normalized.strip("._") or "unknown"


class FileMergeDebugWriter:
    def __init__(self, output_dir: str | Path = "debug_output") -> None:
        self.output_dir = Path(output_dir)

    def _write_decision_json(
        self, regest_id: str, version: str, content: bytes, artifact_id: str
    ) -> Path:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        output_path = self.output_dir / (
            "ontology_merge_decisions_"
            f"{_safe_filename_part(regest_id)}_{_safe_filename_part(version)}_"
            f"{artifact_id}.json"
        )
        output_path.write_bytes(content)
        return output_path

    def write_decisions(self, regest_id: str, version: str, content: bytes) -> str:
        return _artifact_path(
            self._write_decision_json(regest_id, version, content, uuid.uuid4().hex)
        )

    def write_merge(
        self,
        regest_id: str,
        version: str,
        target_version: str,
        decisions: bytes,
        merged_turtle: bytes,
    ) -> MergeDebugPaths:
        artifact_id = uuid.uuid4().hex
        decision_path = self._write_decision_json(
            regest_id, version, decisions, artifact_id
        )
        merged_path = self.output_dir / (
            "ontology_merged_"
            f"{_safe_filename_part(target_version)}_"
            f"{_safe_filename_part(regest_id)}_"
            f"{_safe_filename_part(version)}_{artifact_id}.ttl"
        )
        merged_path.write_bytes(merged_turtle)
        return MergeDebugPaths(
            _artifact_path(decision_path), _artifact_path(merged_path)
        )
