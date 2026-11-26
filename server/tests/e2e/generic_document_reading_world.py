"""The two RG vitae of `rg_document_reading_world`, accepted, in a project that binds no view
item: DMW's generic document view (document-view.md DV-5), for the walk beside RG's."""

from __future__ import annotations

from functools import partial

from tests.e2e.rg_document_reading_world import stage
from tests.e2e.sandbox_seed import staged_in_process

if __name__ == "__main__":
    raise SystemExit(staged_in_process(partial(stage, with_view=False)))
