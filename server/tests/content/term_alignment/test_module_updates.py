"""What an import's review names first (3 Dec, IM-DATA-MODEL: the review page says first what
to do now, and the version shows as data, not in an item name): each moved module with its
repository, branch, commit before and after, the release its file names before and after, and
the pin's licence before and after (built provisionally 2026-12-09). Pure; fictional pins and
modules."""

from __future__ import annotations

import hashlib
from typing import Final

from dmw.content.ontology.model_graph import ModelGraph, ModuleGraph, model_graph
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.term_alignment.upstream_modules import (
    ModuleUpdate,
    UpstreamModule,
    UpstreamModules,
    module_updates,
)
from dmw.kernel.refs import VersionRef
from tests.fictional_ontologies import PREFIXES

CORE: Final = "019a0000-0000-7000-8000-000000000001"
EVENTS: Final = "019a0000-0000-7000-8000-000000000002"
REPOSITORY: Final = "https://github.com/Fictional/Ontology"
OLD: Final = "a" * 40
NEW: Final = "b" * 40


def _pin(
    module: str, commit: str, text: str, ref: str = "main", licence: str | None = None
) -> UpstreamModule:
    return UpstreamModule(
        module=module,
        repository=REPOSITORY,
        commit=commit,
        path=f"src/{module[-1]}.ttl",
        sha256=hashlib.sha256(text.encode()).hexdigest(),
        ref=ref,
        licence=licence,
    )


def _content(item_id: str, release: str) -> bytes:
    return (
        PREFIXES
        + f'<http://example.invalid/{item_id}> a owl:Ontology ; owl:versionInfo "{release}" .'
    ).encode()


def _blob(item_id: str, release: str) -> str:
    return hashlib.sha1(_content(item_id, release), usedforsecurity=False).hexdigest()


def _model(releases: dict[str, str]) -> ModelGraph:
    syntax = OxigraphRdfSyntax()
    modules = []
    for item_id, release in releases.items():
        content = _content(item_id, release)
        parsed = syntax.parse_turtle(content, maximum_triples=100)
        blob = _blob(item_id, release)
        modules.append(
            ModuleGraph(
                reference=VersionRef.parse(f"{item_id}@{blob}"),
                # The item's name as stored, which need not say its release.
                name=f"Fictional 0.11.0: {item_id[-1]}",
                prefixes=dict(parsed.prefixes),
                graph=canonical_graph(parsed.triples, syntax),
            )
        )
    return model_graph(modules)


def test_an_import_names_each_moved_module_with_its_files_own_release_before_and_after() -> None:
    base = UpstreamModules(
        modules=(_pin(CORE, OLD, "core 1", licence="CC BY 4.0"), _pin(EVENTS, OLD, "events"))
    )
    head = UpstreamModules(
        modules=(_pin(CORE, NEW, "core 2", licence="CC BY-NC-ND 4.0"), _pin(EVENTS, OLD, "events"))
    )

    updates = module_updates(
        base,
        head,
        _model({CORE: "0.11.0", EVENTS: "0.11.0"}),
        _model({CORE: "0.13.0", EVENTS: "0.11.0"}),
    )

    # The unmoved module is not listed; the release comes from the file, not the item name, and
    # a changed licence shows before the merge.
    assert updates == (
        ModuleUpdate(
            module=CORE,
            name="Fictional 0.11.0: 1",
            item_version=f"{CORE}@{_blob(CORE, '0.13.0')}",
            repository=REPOSITORY,
            old_ref="main",
            ref="main",
            old_commit=OLD,
            new_commit=NEW,
            old_release="0.11.0",
            new_release="0.13.0",
            old_licence="CC BY 4.0",
            licence="CC BY-NC-ND 4.0",
        ),
    )


def test_a_change_that_moves_no_pin_names_no_update() -> None:
    pins = UpstreamModules(modules=(_pin(CORE, OLD, "core 1"),))
    model = _model({CORE: "0.11.0"})

    assert module_updates(pins, pins, model, model) == ()
    assert module_updates(None, None, model, model) == ()


def test_a_first_pin_has_no_commit_before() -> None:
    head = UpstreamModules(modules=(_pin(CORE, NEW, "core 2"),))

    [update] = module_updates(None, head, _model({}), _model({CORE: "0.13.0"}))

    assert (update.old_commit, update.old_release, update.new_release) == (None, None, "0.13.0")


def test_a_switch_to_another_branch_at_the_same_file_is_named_too() -> None:
    """Sol r1 P2: an import that only follows another branch proposes a change, so it says so."""
    base = UpstreamModules(modules=(_pin(CORE, OLD, "core 1"),))
    head = UpstreamModules(modules=(_pin(CORE, OLD, "core 1", ref="release"),))
    model = _model({CORE: "0.11.0"})

    [update] = module_updates(base, head, model, model)

    assert (update.old_ref, update.ref, update.old_commit, update.new_commit) == (
        "main",
        "release",
        OLD,
        OLD,
    )
