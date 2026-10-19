"""Knowledge data (module D). Specs: docs/components/checks.md (built in M2).

Owns extracted graphs with their provenance, check reports and exports. Stores a step's
extracted data, runs SHACL and competency-question checks, and exports datasets.

Built in M2: the embedded check engine behind the kernel's check contract
(`dmw.kernel.checks`): SHACL with pySHACL, OWL 2 RL closure with `reasonable`, competency
questions and consistency rules as SPARQL on Oxigraph, all within configured limits.

May import project content (B) and the kernel. Other modules and the API use only what
this package exports.
"""

from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.data.checks.engine_threads import CheckEngineUnavailableError, EngineThreadsState
from dmw.data.checks.outcomes import CheckLimits
from dmw.data.module import DataModule, build_check_engine, open_data_module

__all__ = [
    "CheckEngineUnavailableError",
    "CheckLimits",
    "DataModule",
    "EmbeddedCheckEngine",
    "EngineThreadsState",
    "build_check_engine",
    "open_data_module",
]
