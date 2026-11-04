"""The codec that writes item files as the server stores them, and the stored bytes of an item
file outside a running server.

The server builds its codec from its content settings (`item_file_codec`). A seed load asks for
the bytes the server would store for a file it ships (`stored_item_bytes`): RDF items and
examples are stored in canonical form, so their stored blob is not the file's (F158 part 2c).
Both go through the one codec; limits only refuse a file, they never change the bytes.
"""

from __future__ import annotations

from functools import cache
from typing import TYPE_CHECKING

from dmw.content.process.definition_files import DefinitionLimits
from dmw.content.project.item_files import ItemFileCodec, read_item_file
from dmw.content.project.rdf_item_files import RdfItemCodec, RdfItemLimits
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.config import shipped_content_settings

if TYPE_CHECKING:
    from dmw.kernel.config import ContentSettings


def item_file_codec(settings: ContentSettings) -> ItemFileCodec:
    return ItemFileCodec(
        rdf=RdfItemCodec(
            syntax=OxigraphRdfSyntax(),
            limits=RdfItemLimits(
                maximum_item_bytes=settings.maximum_item_bytes,
                maximum_item_triples=settings.maximum_item_triples,
            ),
        ),
        definition_limits=DefinitionLimits(
            maximum_item_bytes=settings.maximum_item_bytes,
            maximum_prompt_characters=settings.maximum_prompt_characters,
            maximum_labels_per_list=settings.maximum_labels_per_list,
            maximum_workflow_steps=settings.maximum_workflow_steps,
            maximum_workflow_depth=settings.maximum_workflow_depth,
            maximum_tool_file_bytes=settings.maximum_tool_file_bytes,
            maximum_skill_description_characters=settings.maximum_skill_description_characters,
        ),
        capability_vocabulary=settings.vocabulary(),
    )


def stored_item_bytes(file: bytes) -> bytes:
    """The bytes the server stores for the item file `file`, within the shipped limits;
    `STORED_CONTENT_INVALID` if it is no item file, as when it is read."""
    item = read_item_file(file)
    return _shipped_codec().serialise(item.item_id, item.content)


@cache
def _shipped_codec() -> ItemFileCodec:
    return item_file_codec(shipped_content_settings())
