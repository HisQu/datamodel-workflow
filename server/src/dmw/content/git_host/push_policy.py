"""Which pushes DMW's Git host accepts, per collection kind (ADR-0022, M3-10).

A pure function: ref names, kind and pusher in, a rule out. Module A has already decided
that the pusher may push to the project at all. Built provisionally, awaiting
acceptance: this decides who may push and merge.

- Project content and corpora: `main` is refused, because it moves by reviewed merge. Any
  other branch becomes a proposal under `proposals/<user>/`.
- Sources: a maintainer pushes `main` (fast-forward only) and other branches as they are.
  Anyone else gets proposals for other branches and a refusal for `main`.
- Workspaces: a member pushes only to their own `users/<own id>/...` branches. The shared
  state is merged by the server, so everything else is refused.

Refs under `change-sets/` and `proposals/` belong to module B; a push never writes them.
Only a workspace's own personal branches may be deleted.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.model import PushRule, PushVerdict
from dmw.content.versioning.ports import ReferenceName
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.content.git_host.model import Pusher, RefUpdateRequest

HEADS_PREFIX: Final = "refs/heads/"
PROPOSALS_DIRECTORY: Final = "proposals"
USERS_DIRECTORY: Final = "users"
_RESERVED_DIRECTORIES: Final = frozenset({"change-sets", PROPOSALS_DIRECTORY})


def proposal_reference(pusher: Pusher, branch: str) -> ReferenceName:
    """Where a pushed branch is kept as a proposal: `refs/heads/proposals/<user>/<branch>`."""
    return ReferenceName(f"{HEADS_PREFIX}{PROPOSALS_DIRECTORY}/{pusher.user_id}/{branch}")


def decide_push(
    kind: CollectionKind, main_branch_name: str, pusher: Pusher, request: RefUpdateRequest
) -> PushRule:
    """The rule for one requested ref move."""
    name = str(request.ref)
    branch = name.removeprefix(HEADS_PREFIX)
    refusal = _fixed_refusal(name, branch)
    if refusal is not None:
        return _refused(refusal)
    if kind is CollectionKind.WORKSPACE:
        return _workspace_rule(pusher, request, branch)
    if request.new is None:
        return _refused("Only your own workspace branches can be deleted.")
    if branch == main_branch_name:
        return _main_rule(kind, pusher, request)
    if kind is CollectionKind.SOURCE and pusher.is_source_maintainer:
        return PushRule(PushVerdict.ACCEPTED, request.ref)
    return _proposal(pusher, branch)


def _workspace_rule(pusher: Pusher, request: RefUpdateRequest, branch: str) -> PushRule:
    if branch.startswith(f"{USERS_DIRECTORY}/{pusher.user_id}/"):
        return PushRule(PushVerdict.ACCEPTED, request.ref)
    if request.new is None:
        return _refused("Only your own workspace branches can be deleted.")
    return _refused(
        "In a workspace you push to your own branches, users/<your id>/...; "
        "the shared state is merged by the server."
    )


def _fixed_refusal(name: str, branch: str) -> str | None:
    if not name.startswith(HEADS_PREFIX):
        return "Only branches can be pushed."
    if branch.split("/", maxsplit=1)[0] in _RESERVED_DIRECTORIES:
        return "This branch name is reserved for DMW's own change sets and proposals."
    return None


def _main_rule(kind: CollectionKind, pusher: Pusher, request: RefUpdateRequest) -> PushRule:
    if kind is not CollectionKind.SOURCE:
        return _refused("The accepted version moves by reviewed merge; push a branch.")
    if not pusher.is_source_maintainer:
        return _refused("Only a source's maintainers push to its main branch.")
    return PushRule(PushVerdict.ACCEPTED, request.ref, require_fast_forward=True)


def _proposal(pusher: Pusher, branch: str) -> PushRule:
    try:
        return PushRule(PushVerdict.PROPOSED, proposal_reference(pusher, branch))
    except DmwError:
        return _refused("This branch name is not supported.")


def _refused(reason: str) -> PushRule:
    return PushRule(PushVerdict.REFUSED, None, reason=reason)
