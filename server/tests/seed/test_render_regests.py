"""Spec: RG's regest tool keeps DMW's one seam on Daniel's newest viewer (F84 D-07, B-2):
`term_link(self, node, content, *args, **kwargs)` calls the viewer's own, so its hover
definition stays, and adds the click that asks the app to open the term; a term not of the
model version is left as the viewer made it. The viewer runs only from the pinned bytes
(D-15), and the page comes without its own brand and language switch (H-11). A fake viewer
stands in: the real one is pinned, never copied. Fictional terms only."""

from __future__ import annotations

import hashlib
import sys
import types
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import URIRef

if TYPE_CHECKING:
    from collections.abc import Iterator

TOOL: Final = Path(__file__).resolve().parents[2] / "seed/rg-library/items/tools/render-regests.py"
PERSON: Final = URIRef("https://example.invalid/fictional#Person")
PLACE: Final = URIRef("https://example.invalid/fictional#Place")


class _FakeViewer:
    """The seam as the viewer at the pinned commit has it."""

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        self.calls: list[tuple[object, ...]] = []

    def term_link(self, node: object, content: str, always: bool = False, cls: str = "term") -> str:  # noqa: FBT001, FBT002 - the viewer's own signature
        self.calls.append((node, content, always, cls))
        return f'<span class="{cls}" tabindex="0" data-term="{node}">{content}</span>'


@pytest.fixture
def tool() -> Iterator[types.ModuleType]:
    """The tool's module, with a stand-in for the connector's SDK."""
    sdk = types.ModuleType("dmw_tool_sdk")
    sdk.path_inside = lambda root, relative, _what: Path(root) / relative  # type: ignore[attr-defined]
    for name in ("file_reference", "output_folder", "read_request", "write_result"):
        setattr(sdk, name, None)
    sys.modules["dmw_tool_sdk"] = sdk
    # Compiled from its source, so no bytecode lands beside the seed's items.
    module = types.ModuleType("render_regests")
    exec(compile(TOOL.read_bytes(), str(TOOL), "exec"), module.__dict__)  # noqa: S102 - the reviewed tool
    try:
        yield module
    finally:
        del sys.modules["dmw_tool_sdk"]


def test_a_term_keeps_the_viewers_hover_and_gains_dmws_click(tool: types.ModuleType) -> None:
    viewer = types.SimpleNamespace(Viewer=_FakeViewer)
    shown = tool.dmw_viewer(viewer, frozenset({PERSON}))()

    linked = shown.term_link(PERSON, "Person", cls="kind")
    other = shown.term_link(PLACE, "Place", True)  # noqa: FBT003 - the viewer passes it so

    assert shown.calls == [(PERSON, "Person", False, "kind"), (PLACE, "Place", True, "term")]
    assert linked.startswith(f'<span data-dmw-term="{PERSON}" onclick="parent.postMessage(')
    assert 'class="kind" tabindex="0" data-term=' in linked, "the viewer's hover stays"
    assert other == f'<span class="term" tabindex="0" data-term="{PLACE}">Place</span>'


def test_only_the_pinned_bytes_run(tool: types.ModuleType, tmp_path: Path) -> None:
    viewer_file = tmp_path / tool.VIEWER
    viewer_file.parent.mkdir(parents=True)
    viewer_file.write_bytes(b"class Viewer:\r\n    pass\r\n")

    with pytest.raises(SystemExit, match="not the pinned"):
        tool.pinned_viewer(tmp_path)

    lf = hashlib.sha256(b"class Viewer:\n    pass\n").hexdigest()
    setattr(tool, "VIEWER_SHA256", lf)  # noqa: B010 - the pin a test checkout matches
    assert hasattr(tool.pinned_viewer(tmp_path), "Viewer"), "CRLF and LF checkouts match"


def test_the_page_brings_no_brand_or_language_switch_of_its_own(tool: types.ModuleType) -> None:
    page = tool.embedded('<html><head></head><body><div class="bar"></div></body></html>')

    assert ".bar .brand" in page
    assert '.seg[data-key="lang"]' in page
    assert "dmw-display" in page.split("<body>")[1], "the app tells it DMW's language and colours"
