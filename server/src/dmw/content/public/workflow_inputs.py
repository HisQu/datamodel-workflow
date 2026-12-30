"""What a Workflow made from finished steps asks a person for, and what a run gave that it may
keep as a default there (reviews.md R-8; public, Q-132)."""

from dmw.content.process.declarations.open_inputs import asking_for, may_keep, needs_entry
from dmw.content.process.declarations.workflow_declarations import with_kept_defaults

__all__ = ["asking_for", "may_keep", "needs_entry", "with_kept_defaults"]
