"""`dmw-seed-processes`: load a seed's processes into a project.

    uv run dmw-seed-processes --project demo --email ada@example.invalid
    uv run dmw-seed-processes --project reports --email ada@example.invalid \
        --seed-directory /path/to/project [--with-prepared]
    uv run dmw-seed-processes --project texts --email ada@example.invalid \
        --seed-directory seed/texts --corpus-documents ../.local/text-import/sample.jsonl

The server must be running. The password is asked for, or read from standard input with
`--password-stdin`; it is never taken from an argument or the environment.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.seeding.api_client import DmwApiClient
from dmw.seeding.corpus_loading import recorded_source_commit
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.process_seed import read_process_seed
from dmw.seeding.process_seeding import seed_libraries, seed_processes
from dmw.seeding.urllib_transport import REQUEST_TIMEOUT_SECONDS, UrllibTransport

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.seeding.draft_pins import DraftPins
    from dmw.seeding.process_seed import ProcessSeed
    from dmw.seeding.process_seeding import SeedReport
    from dmw.seeding.saved_run_seeding import SavedRunReport

DEFAULT_SERVER_ORIGIN: Final = "http://127.0.0.1:8000"
DEFAULT_SEED_DIRECTORY: Final = Path("seed") / "processes"
EXIT_CODE_FAILED: Final = 1


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    try:
        seed = _read_seed(options)
        password = read_password(read_from_stdin=options.password_stdin)
        api = DmwApiClient(UrllibTransport(options.server, options.request_timeout_seconds))
        user = api.log_in(options.email, password)
        if options.show_corpus_source:
            sys.stdout.write(_corpus_sources(api, options.project))
            return 0
        loaded = [library for library in seed.libraries if library.seed is not None]
        # A move loads the corpus alone, no library either (process_seeding.py).
        libraries = () if options.move_corpus_source else seed_libraries(api, seed, user=user)
        for library, library_report in zip(loaded if libraries else [], libraries, strict=True):
            sys.stdout.write(_report_text(library.project, library_report))
        project = options.project or options.project_id
        report = seed_processes(
            api,
            seed,
            project_name=project,
            user=user,
            project_id=options.project_id,
            origin=options.server,
            move_corpus_source=options.move_corpus_source,
        )
    except SeedingFailedError as error:
        sys.stderr.write(f"Seeding stopped: {error.message}\n")
        return EXIT_CODE_FAILED
    sys.stdout.write(_report_text(project, report))
    return 0


def _read_seed(options: argparse.Namespace) -> ProcessSeed:
    if options.replace_seeded and (options.move_corpus_source or options.show_corpus_source):
        message = "--replace-seeded cannot be combined with a corpus-only option."
        raise SeedingFailedError(message)
    return read_process_seed(
        options.seed_directory,
        with_prepared=options.with_prepared,
        corpus_documents=options.corpus_documents,
        without_saved_runs=options.without_saved_runs,
        replace_seeded=options.replace_seeded,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dmw-seed-processes",
        description="Load a seed (by default the fictional example processes: the v1 "
        "workflow as DMW Workflows, steps, prompts, tools, skills and artifacts) and its "
        "corpus, if it has one, into a project, one merged change set per layer of items. "
        "Running it again adds only what is missing.",
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--project", help="the project's name; made if missing")
    target.add_argument(
        "--project-id",
        help="the project's ID: load into exactly that project, never make one (for a "
        "server that has several projects of one name)",
    )
    parser.add_argument("--email", required=True, help="a user who may create the project")
    parser.add_argument(
        "--server",
        default=DEFAULT_SERVER_ORIGIN,
        help=f"the origin of app and API (default {DEFAULT_SERVER_ORIGIN})",
    )
    parser.add_argument(
        "--seed-directory",
        type=Path,
        default=DEFAULT_SEED_DIRECTORY,
        help=f"the seed folder (default {DEFAULT_SEED_DIRECTORY}, from server/)",
    )
    parser.add_argument(
        "--with-prepared",
        action="store_true",
        help="after items/, load the seed's prepared/ layer as a second change set; it gives "
        "definitions the project holds at other versions the prepared versions",
    )
    parser.add_argument(
        "--corpus-documents",
        type=Path,
        default=None,
        help="the corpus's documents as import records (JSON lines), in place of the seed's "
        "corpus/documents.jsonl: for a corpus prepared at load time and not committed",
    )
    parser.add_argument(
        "--show-corpus-source",
        action="store_true",
        help="only print the source commit each corpus of the project records, and write "
        "nothing: the check before a load that might move it",
    )
    parser.add_argument(
        "--move-corpus-source",
        action="store_true",
        help="move the project's corpus to documents of another source commit than it records: "
        "propose them as one corpus change set, print what it changes and what rests on it, "
        "and stop; after a curator's merge, the same load records the source. It loads the "
        "corpus only; without it such a load is refused",
    )
    parser.add_argument(
        "--without-saved-runs",
        action="store_true",
        help="load the corpus and items without importing recorded example Threads",
    )
    parser.add_argument(
        "--request-timeout-seconds",
        type=int,
        default=int(REQUEST_TIMEOUT_SECONDS),
        help="maximum wait for each server request (default: 120 seconds); "
        "increase for slow full imports",
    )
    parser.add_argument(
        "--replace-seeded",
        action="store_true",
        help="replace existing items in items/ that differ from the seed, only if a seed load "
        "made each item's current version; stops before writing if any differing item was edited "
        "outside the loader, and never creates the project",
    )
    parser.add_argument(
        "--password-stdin", action="store_true", help="read the password from standard input"
    )
    return parser


def _corpus_sources(api: DmwApiClient, project_name: str) -> str:
    """Each corpus of the project with the source commit it records; read only."""
    projects = [project for project in api.projects() if project.name == project_name]
    if len(projects) != 1:
        message = f"You see {len(projects)} projects named {project_name!r}, not one."
        raise SeedingFailedError(message)
    lines = [
        f"Corpus {corpus.name!r} ({corpus.latest_version}): source commit "
        + (recorded_source_commit(api, projects[0].id, corpus.corpus_id) or "none recorded")
        for corpus in api.corpora(projects[0].id)
    ]
    return "\n".join(lines or [f"Project {project_name!r} has no corpus."]) + "\n"


def read_password(*, read_from_stdin: bool) -> str:
    password = sys.stdin.readline().rstrip("\r\n") if read_from_stdin else getpass.getpass()
    if not password:
        message = "No password given."
        raise SeedingFailedError(message)
    return password


def _report_text(project_name: str, report: SeedReport) -> str:
    corpus = report.corpus
    lines = [
        f"Project {project_name!r} ({report.project_id})"
        + (": created" if report.project_created else ": found"),
        "Curator of: " + (", ".join(report.curated_kinds_added) or "nothing new"),
        "Corpus: none in this seed"
        if corpus is None
        else f"Corpus {corpus.corpus_id}: "
        + ("new version " if corpus.corpus_changed else "unchanged at ")
        + corpus.corpus_version,
        *(
            ()
            if corpus is None
            else (
                "Source provenance: "
                + (corpus.source_provenance or "not recorded; no matching source evidence"),
            )
        ),
        *(
            f"Items in {layer.name}/: {layer.items_added} added, {layer.items_replaced} "
            f"replaced, {layer.items_present} already there"
            for layer in report.layers
        ),
        "Merged change sets: " + (", ".join(report.merged_change_set_ids) or "none needed"),
        *(
            f"History {past.title!r}: {past.change_sets_replayed} change sets replayed"
            + _edited_replays(past)
            + (
                f"; the project is past {len(past.replays_past)}: " + "; ".join(past.replays_past)
                if past.replays_past
                else ""
            )
            for past in report.history
        ),
        *(f"Library pinned: {pin}" for pin in report.library_pins),
        *(() if report.draft_pins is None else (_draft_pins_text(report.draft_pins),)),
        *(
            ()
            if report.runs_retired is None
            else (
                f"Retired Runs: {report.runs_retired.retired} removed, "
                f"{report.runs_retired.kept} kept as people built on them"
                + "".join(
                    f", {count} {kind}"
                    for kind, count in report.runs_retired.built_on.items()
                    if count
                ),
            )
        ),
        *(
            f"Hosted source {source.name!r} ({source.repository_id}): {source.commit}, "
            + source.outcome
            for source in report.hosted_sources
        ),
        *(
            f"Saved run {run.title!r}: "
            + (
                f"OMITTED: {run.omitted_reason}"
                if run.omitted_reason is not None
                else ("" if run.thread_id is None else f"Thread {run.thread_id}, ")
                + f"{run.change_sets_replayed} change sets replayed"
                + _edited_replays(run)
            )
            for run in report.saved_runs
        ),
    ]
    return "\n".join(lines) + "\n"


def _draft_pins_text(pins: DraftPins) -> str:
    """What the load completed of the pins its drafts follow; a draft changed in DMW since
    the seed loaded it is named, since its first import is refused until a person decides."""
    done = [f"{len(pins.recorded)} drafts recorded"] + (["pins bound"] if pins.bound else [])
    edited = (
        f"; NOT RECORDED, changed in DMW since the seed loaded them: {', '.join(pins.edited)}"
        if pins.edited
        else ""
    )
    return f"Draft pins: {', '.join(done)}{edited}"


def _edited_replays(run: SavedRunReport) -> str:
    """Open replays edited after seeding are left as they are; the operator decides."""
    if not run.edited_replays_left:
        return ""
    titles = ", ".join(repr(title) for title in run.edited_replays_left)
    return f"; LEFT AS EDITED after seeding, not resumed: {titles}"


if __name__ == "__main__":
    sys.exit(main())
