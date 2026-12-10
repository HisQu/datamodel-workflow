"""The project's upstream pins as a content version holds them (TA-2): the pins bound to
`upstream_modules`, the stored files of the items they name, and which of those changed in
DMW since their import, with the licence guard over them (`upstream_licences`; built
provisionally 2026-12-09, awaiting acceptance). Synchronous.
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

from pydantic import ValidationError

from dmw.content.project.item_files import display_name, read_item_file
from dmw.content.services.process.version_catalog import searched_modules
from dmw.content.services.project.bound_artifacts import UnreadableArtifact, bound_artifact
from dmw.content.term_alignment.upstream_items import PINNED_KINDS
from dmw.content.term_alignment.upstream_licences import (
    ChangedUpstreamItem,
    may_share_changed,
    modified_items,
    require_shareable,
)
from dmw.content.term_alignment.upstream_modules import (
    UPSTREAM_MODULES_ROLE,
    UpstreamModules,
    require_one_pin_per_module,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.content.process.artifacts import StoredArtifact
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.version_catalog import SearchedModules
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


def upstream_modules(
    context: ContentContext, version: CollectionVersionRef
) -> UpstreamModules | None:
    """The pins the project binds to `upstream_modules`; `None` if it binds none, or if
    the artifact cannot be read, so that every new term gets the rules. Synchronous."""
    try:
        bound = bound_upstream_modules(context, version)
    except DmwError:
        return None
    return None if bound is None else bound[2]


def pinned_repositories(context: ContentContext, version: CollectionVersionRef) -> dict[str, str]:
    """The repository each pinned module of `version` comes from, by item ID: what decides the
    modules its checks hold (`check_requests.version_checks`). Empty when it pins nothing or
    its pins can't be read, so every module stays checked. Synchronous."""
    pins = upstream_modules(context, version)
    return {} if pins is None else {pin.module: str(pin.repository) for pin in pins.modules}


def bound_upstream_modules(
    context: ContentContext, version: CollectionVersionRef
) -> tuple[VersionRef, StoredArtifact, UpstreamModules] | None:
    """The artifact the project binds to `upstream_modules`, with its pins; `None` if it
    binds none, `INVALID_VALUE` if it cannot be read or names a module twice (pins stored
    before admission refused that are ambiguous: no import plans on them and they exempt no
    term). Synchronous."""
    bound = bound_artifact(context, version, UPSTREAM_MODULES_ROLE)
    if bound is None:
        return None
    if isinstance(bound, UnreadableArtifact):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The artifact bound to the role {UPSTREAM_MODULES_ROLE} {bound.problem}.",
        )
    try:
        pins = UpstreamModules.model_validate(bound[1].content.content)
    except ValidationError as error:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The upstream modules artifact does not follow its schema.",
            cause=error,
        ) from error
    require_one_pin_per_module(pins)
    return bound[0], bound[1], pins


def modified_upstream_items(
    context: ContentContext, version: CollectionVersionRef
) -> frozenset[str]:
    """The pinned items `version` holds changed in DMW since their import (`modified_items`);
    none when the project pins nothing or its pins can't be read. Synchronous."""
    pins = upstream_modules(context, version)
    return frozenset() if pins is None else _modified(context, version, pins)


def require_shareable_items(
    context: ContentContext,
    version: CollectionVersionRef,
    shared: Collection[ItemId] | None = None,
) -> None:
    """Refuse to publish `shared` of `version` (`None`: every item it holds) while one is a
    pinned item changed in DMW under a licence that forbids sharing derivatives
    (`require_shareable`; built provisionally 2026-12-09, awaiting acceptance). Pins that
    can't be read refuse too: nothing is published on a guess. Synchronous."""
    bound = bound_upstream_modules(context, version)
    if bound is None:
        return
    pins = bound[2]
    require_shareable(
        pins,
        _modified(context, version, pins),
        None if shared is None else {str(item) for item in shared},
    )


def _modified(
    context: ContentContext, version: CollectionVersionRef, pins: UpstreamModules
) -> frozenset[str]:
    """`modified_items` of the items `version` holds, by their stored files."""
    stored = _stored_items(context, version, pins)
    return modified_items(pins, {module: found[0] for module, found in stored.items()})


def _stored_items(
    context: ContentContext, version: CollectionVersionRef, pins: UpstreamModules
) -> dict[str, tuple[str, bytes]]:
    """Each pinned item `version` holds, by item ID: its stored file's SHA-256 and bytes."""
    items = searched_modules(context, version)
    stored: dict[str, tuple[str, bytes]] = {}
    for pin in pins.modules:
        found = pinned_item_file(items, pin.module)
        if found is not None:
            stored[pin.module] = (hashlib.sha256(found[1]).hexdigest(), found[1])
    return stored


def pinned_item_file(items: SearchedModules, module: str) -> tuple[VersionRef, bytes] | None:
    """The item a pin names (`module`) as `items` hold it, with its stored file; `None` if
    they hold none."""
    reference = items.own_item(PINNED_KINDS, ItemId.parse(module))
    stored = None if reference is None else items.read_blob(reference.version)
    return None if reference is None or stored is None else (reference, stored)


def changed_upstream_items(
    context: ContentContext, base: CollectionVersionRef, head: CollectionVersionRef
) -> tuple[ChangedUpstreamItem, ...]:
    """The pinned items `head` holds changed since their import (`modified_items`) whose
    stored file `base` holds otherwise: what a change set changes away from upstream, in pin
    order. Synchronous."""
    pins = upstream_modules(context, head)
    if pins is None:
        return ()
    at_head = _stored_items(context, head, pins)
    base_pins = upstream_modules(context, base)
    at_base = {} if base_pins is None else _stored_items(context, base, base_pins)
    modified = modified_items(pins, {module: found[0] for module, found in at_head.items()})
    return tuple(
        ChangedUpstreamItem(
            pin=pin,
            name=display_name(
                read_item_file(at_head[pin.module][1]).content.item_kind,
                at_head[pin.module][1],
                None,
            ),
            shareable=may_share_changed(pin),
        )
        for pin in pins.modules
        if pin.module in modified
        and at_head[pin.module][0] != (at_base.get(pin.module) or ("", b""))[0]
    )
