"""The server suite's shards by path, for the merge gate's lanes (plan.py): which paths under
server/ each shard runs, and the tests whose needs decide a shard's job. Each test runs in
exactly one shard: the one declaring the most specific path that holds it, and a shard leaves out
the other shards' paths inside its own (selection.py)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .common import Container

# Server tests that start containers of their own beside the MongoDB stack, each with what it runs
# at one time and the limits it starts them with: a unit whose selection reaches one declares them
# too (declared.py). The fleet stops a declared job that starts another container, so a new test
# that starts one adds its row here. gate-phases.json's container events list them as they end.
OWN_CONTAINER_TESTS: Final[Mapping[str, tuple[Container, ...]]] = {
    # The backup proof's one-shot containers, one after another.
    "tests/setup/test_deploy_setup.py": (
        {"name": "backup-one-shot", "memory_gb": 0.125, "cpus": 1.0},
    ),
    # The F144 proof's own mongod.
    "tests/setup/test_disposable_mongo.py": (
        {"name": "unmarked-mongod", "memory_gb": 0.5, "cpus": 1.0},
    ),
}
# Server tests of checks that read TypeScript through the web app's compiler: a unit whose
# selection reaches them installs the web app's packages first, so they never find them missing
# (server-rest of merge gate b7ee0d6c6 failed 7 of them in a slot without them, 16 Nov 2026).
WEB_PACKAGE_TESTS: Final = (
    "tests/setup/test_test_waits.py",
    "tests/setup/test_typing_escapes_check.py",
)
# The test modules of the shipped library's session install (tests/api/shipped_library.py): it
# replays the library's history, 3 to 9 minutes on one worker, once per pytest session. Spread over
# the api, seeding and rest shards it ran three times a merge gate, each the longest test of its
# shard (merge gate 65327ec84, 1 Dec 2026: 253 s in api, 495 s in seeding, 495 s in rest), so they
# share one shard. test_gate_plan.py checks that every module of its group is listed here. The
# upgrade tests install the library too, from the previous release, each 7 to 9 minutes on its own
# worker (dmw-gate-focused-32381f54-e7424679: 485 s), so they run beside that install.
SHIPPED_LIBRARY_TESTS: Final = (
    "tests/api/test_dmw_library_history.py",
    "tests/api/test_dmw_library_labels.py",
    "tests/api/test_dmw_library_restart.py",
    "tests/api/test_dmw_library_retirement.py",
    "tests/api/test_dmw_library_upgrade.py",
    "tests/api/test_dmw_library_upgrade_projects.py",
    "tests/api/test_shipped_library_versions.py",
    "tests/content/upgrades/test_process_ontology_upgrade.py",
    "tests/e2e/test_library_import_self_service.py",
    "tests/seed/test_dmw_process_ontology_pins.py",
    "tests/seed/test_dmw_process_ontology_seed.py",
    "tests/seed/test_dmw_process_ontology_self_walk.py",
    "tests/seeding/test_process_checks_gate.py",
    "tests/seeding/test_rg_seed_loads.py",
)
# Declared paths under server/, balanced by measured test-minutes: their sums at merge gate
# 65327ec84 (1 Dec 2026), the library's modules apart, beside each. `rest` holds every test outside
# the others' paths, so a new folder runs there and none goes unrun; test_gate_plan.py checks that
# each path exists and that a path inside another names a file. At 4 workers a shard runs in about
# a quarter of its test-minutes plus its longest test; the old rest (53.5) ran 17-24 min.
SHARDS: Final[Mapping[str, tuple[str, ...]]] = {
    "api": ("tests/api",),  # 13.8
    "seeding": ("tests/seeding", "tests/seed"),  # 8.3
    "threads": ("tests/threads",),  # 25.3
    "library": SHIPPED_LIBRARY_TESTS,  # one install, then 1-2 minutes of its tests
    "content": ("tests/content",),  # 17.7
    # Its own shard, so no other asks for these containers' limits.
    "containers": tuple(OWN_CONTAINER_TESTS),
    "rest": (),  # 27.0: e2e, data, setup, accounts, source_control, kernel, the top level
}
