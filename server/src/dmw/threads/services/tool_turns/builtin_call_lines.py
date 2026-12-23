"""The built-in tools' own one-line accounts, from their recorded output values."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.checks import CheckStatus
from dmw.threads.domain.call_lines import CallLine, check_call_line, fill_call_line
from dmw.threads.preparation.step_catalogue.derived_records_catalogue import (
    derived_records_publication_status,
)
from dmw.threads.preparation.step_catalogue.ontology_release_catalogue import (
    ontology_publication_status,
)
from dmw.threads.preparation.step_catalogue.release_catalogue import publication_status
from dmw.threads.preparation.step_catalogue.upstream_proposal_catalogue import (
    upstream_proposal_status,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.threads.domain.turn_entries import ToolCallLine
    from dmw.threads.protocol.tool_turns import ToolValue


_IMPORT_MERGE_LINES: Final = {
    "merged": CallLine(en="Import → merged into the corpus", de="Import → ins Korpus übernommen"),
    "waiting_for_curator": CallLine(
        en="Import → waits for a curator under Corpus imports",
        de="Import → wartet auf die Kuration unter Korpusimporte",
    ),
    "rules_merged_import_waiting": CallLine(
        en="Rules → merged; import → waits for a curator under Corpus imports",
        de="Regeln → übernommen; Import → wartet auf die Kuration unter Korpusimporte",
    ),
    "not_merged": CallLine(en="Import → not merged", de="Import → nicht übernommen"),
}
"""`builtin:merge_corpus_import@1`, by its `merged` output (`ImportMergeOutcome`)."""

BUILTIN_CALL_LINES: Final = {
    "builtin:run_checks@1": CallLine(en="Passed", de="Bestanden"),
    "builtin:check_annotations@1": CallLine(
        en="Checked the annotations → {status:status}",
        de="Annotationen geprüft → {status:status}",
    ),
    "builtin:save_annotations@1": CallLine(
        en="Saved the annotations → completed", de="Annotationen gespeichert → abgeschlossen"
    ),
    "builtin:import_upstream_modules@1": CallLine(
        en="Read the upstream modules → completed",
        de="Vorgelagerte Module gelesen → abgeschlossen",
    ),
    "builtin:take_over_versions@1": CallLine(
        en="Planned the new versions to take over → completed",
        de="Zu übernehmende neue Versionen geplant → abgeschlossen",
    ),
    "builtin:select_ontology_slice@1": CallLine(
        en="Selected the ontology slice → completed",
        de="Ontologie-Ausschnitt gewählt → abgeschlossen",
    ),
    "builtin:import_document_records@1": CallLine(
        en="Read the document records → completed",
        de="Dokumentdatensätze gelesen → abgeschlossen",
    ),
    # Its line follows its outcome (`_IMPORT_MERGE_LINES`); this one is its merged line.
    "builtin:merge_corpus_import@1": _IMPORT_MERGE_LINES["merged"],
    "builtin:merge_change_set@1": CallLine(
        en="Merged the change set → completed", de="Änderungssatz übernommen → abgeschlossen"
    ),
    "builtin:flag_unused_memories@1": CallLine(
        en="Flagged unused memories → completed",
        de="Unbenutzte Erinnerungen markiert → abgeschlossen",
    ),
    "builtin:retire_stale_memories@1": CallLine(
        en="Retired stale memories → completed",
        de="Veraltete Erinnerungen stillgelegt → abgeschlossen",
    ),
    "builtin:expire_memory_proposals@1": CallLine(
        en="Discarded unanswered memory proposals → completed",
        de="Unbeantwortete Erinnerungsvorschläge verworfen → abgeschlossen",
    ),
    "builtin:purge_memories@1": CallLine(
        en="Deleted retired and discarded memories → completed",
        de="Stillgelegte und verworfene Erinnerungen gelöscht → abgeschlossen",
    ),
    "builtin:plan_batches@1": CallLine(
        en="Planned batches → {units:unit|units}",
        de="Stapel geplant → {units:Einheit|Einheiten}",
    ),
    "builtin:release_dataset@1": CallLine(
        en="Released the knowledge data → release {version}",
        de="Wissensdaten veröffentlicht → Version {version}",
    ),
    "builtin:export_release@1": CallLine(
        en="ResearchSpace → {status:status}",
        de="ResearchSpace → {status:status}",
    ),
    "builtin:publish_ontology_release@1": CallLine(
        en="Ontology release → {status:status}",
        de="Ontologie-Veröffentlichung → {status:status}",
    ),
    "builtin:assemble_vita_abox@1": CallLine(
        en="Assembled vita ABox → {status:status}",
        de="Vita-ABox zusammengestellt → {status:status}",
    ),
    "builtin:run_plan_units@1": CallLine(
        en="Ran the plan's units → {units:unit|units}",
        de="Einheiten des Plans ausgeführt → {units:Einheit|Einheiten}",
    ),
    "builtin:publish_derived_records@1": CallLine(
        en="Derived records → {status:status}",
        de="Abgeleitete Datensätze → {status:status}",
    ),
    "builtin:propose_upstream_change@1": CallLine(
        en="Proposed upstream → {status:status}",
        de="Upstream vorgeschlagen → {status:status}",
    ),
}

_PUBLICATION_STATUSES: Final = {
    "builtin:export_release@1": publication_status,
    "builtin:publish_ontology_release@1": ontology_publication_status,
    "builtin:publish_derived_records@1": derived_records_publication_status,
    "builtin:propose_upstream_change@1": upstream_proposal_status,
}
"""The publishing tools, whose text output says how the publication went."""

_ARTIFACT_OUTPUTS: Final = {
    "builtin:plan_batches@1": "plan",
    "builtin:assemble_vita_abox@1": "assembly",
    "builtin:run_plan_units@1": "run",
}
"""The batch tools, whose artifact output's content the line reads."""


def builtin_call_line(tool: str, outputs: Mapping[str, ToolValue]) -> ToolCallLine | None:
    if tool == "builtin:merge_corpus_import@1":
        merged = outputs.get("merged")
        chosen = _IMPORT_MERGE_LINES.get(str(merged.value)) if merged is not None else None
        return None if chosen is None else fill_call_line(chosen, {}, {})
    return _listed_call_line(tool, outputs)


def _listed_call_line(tool: str, outputs: Mapping[str, ToolValue]) -> ToolCallLine | None:
    line = BUILTIN_CALL_LINES.get(tool)
    if line is None:
        return None
    values: dict[str, JsonValue] = {}
    if tool in {"builtin:run_checks@1", "builtin:check_annotations@1"}:
        report = outputs.get("report")
        if report is not None and isinstance(report.value, dict):
            values = report.value
        if tool == "builtin:run_checks@1":
            return _check_call_line(values)
    elif tool in _PUBLICATION_STATUSES:
        publication = outputs.get("publication")
        if publication is not None and isinstance(publication.value, str):
            values = {"status": _PUBLICATION_STATUSES[tool](publication.value)}
    elif tool == "builtin:release_dataset@1":
        release = outputs.get("release")
        if release is not None and isinstance(release.value, dict):
            values = release.value
    elif tool in _ARTIFACT_OUTPUTS:
        output = outputs.get(_ARTIFACT_OUTPUTS[tool])
        item = output.value if output is not None else None
        artifact = item.get("content") if isinstance(item, dict) else None
        content = artifact.get("content") if isinstance(artifact, dict) else None
        if isinstance(content, dict):
            values = dict(content)
            if isinstance(content.get("complete"), bool):
                values["status"] = "completed" if content["complete"] else "incomplete"
            units = content.get("units")
            if isinstance(units, list):
                values["units"] = len(units)
    return fill_call_line(line, {}, values)


def _check_call_line(report: dict[str, JsonValue]) -> ToolCallLine | None:
    results = report.get("results")
    if not isinstance(results, list):
        return None
    process = report.get("process_results")
    if isinstance(process, list):
        results = [*results, *process]
    # A question that says whether the data answers it is counted in no status (K-9).
    checked = [
        result for result in results if not isinstance(result, dict) or "answer" not in result
    ]
    statuses = [result.get("status") for result in checked if isinstance(result, dict)]
    counts = {status: statuses.count(status) for status in CheckStatus}
    counts[CheckStatus.NOT_CHECKED] += len(checked) - sum(counts.values())
    status = report.get("status")
    return check_call_line(
        CheckStatus(status) if isinstance(status, str) and status in CheckStatus else None, counts
    )
