"""The seed data no mirrored test folder reaches, and the server tests that load it: a change to
the seed puts them in the focused lane (levels.py)."""

from __future__ import annotations

from typing import Final

# Seed data no mirrored folder reaches, and the test that loads it: the library's process shapes
# and questions run as the semantic gate only there (PG-3, PG-5, ADR-0021; S5's finding at
# e11ebfec8, 31 Oct 2026); its steps set the change-set schemas agents see (batch 73's gate).
SEED_TESTS: Final = (
    ("server/seed/library/items/shapes/", "tests/seeding/test_process_checks_gate.py"),
    (
        "server/seed/library/items/competency-questions/",
        "tests/seeding/test_process_checks_gate.py",
    ),
    ("server/seed/library/items/steps/", "tests/api/mcp/test_published_schemas.py"),
    # The acceptance script on the v1 workflow as processes (WP8b, Q-141), and every seeded
    # Workflow's run to its end (Johannes, 2 Nov 2026); every merge gate runs both in the server
    # suite's rest shard.
    ("server/seed/processes/", "tests/e2e/test_acceptance_script.py"),
    ("server/seed/processes/", "tests/e2e/test_seeded_workflows.py"),
    # Every library Workflow's run to its end in a project that pins the library, and the guard
    # that each has one (same intent); also in the rest shard of every merge gate.
    ("server/seed/library/", "tests/e2e/test_library_workflow_runs.py"),
    ("server/seed/library/", "tests/e2e/test_library_modelling_runs.py"),
    ("server/seed/library/", "tests/e2e/test_library_authoring_runs.py"),
    ("server/seed/library/", "tests/e2e/test_library_knowledge_runs.py"),
    ("server/seed/library/", "tests/e2e/test_library_corpus_and_memory_runs.py"),
    # The RG seed loads on the shipped library as `just seed-rg` loads it (#286: it stopped
    # loading and nothing noticed); a change to either seed runs it.
    ("server/seed/rg/", "tests/seeding/test_rg_seed_loads.py"),
    ("server/seed/library/", "tests/seeding/test_rg_seed_loads.py"),
)
