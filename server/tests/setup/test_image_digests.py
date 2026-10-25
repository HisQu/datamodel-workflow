"""Digest refresh keeps source tags, stages and COPY operands intact."""

from __future__ import annotations

from typing import Final

import pytest

from tests.setup.test_tool_wheels import _load

DIGEST: Final = "sha256:" + "a" * 64


@pytest.mark.parametrize(
    ("prefix", "suffix"),
    [("FROM ", " AS build"), ("COPY --from=", " /uv /bin/uv"), ("    image: ", "")],
)
def test_refresh_preserves_image_line_shape_and_source_tag(prefix: str, suffix: str) -> None:
    module = _load("refresh_image_digests")
    tag = "registry.example.invalid/team/image:1.2"
    source = f"{prefix}{tag}{suffix}\n"
    refreshed = module.refresh_file(source, {tag: DIGEST})
    assert f"# tag: {tag}\n" in refreshed
    assert f"{prefix}registry.example.invalid/team/image@{DIGEST}{suffix}\n" in refreshed
    assert module.refresh_file(refreshed, {tag: DIGEST}) == refreshed
    changed = module.refresh_file(refreshed, {tag: "sha256:" + "b" * 64})
    assert DIGEST not in changed
    assert f"# tag: {tag}\n" in changed


def test_local_stages_are_not_registry_images_and_missing_tags_fail_closed() -> None:
    module = _load("refresh_image_digests")
    local = "COPY --from=build /app/dist /html\n"
    assert module.refresh_file(local, {}) == local
    with pytest.raises(ValueError, match="no preceding tag comment"):
        module.refresh_file(f"FROM python@{DIGEST}\n", {})


def test_hand_pinned_images_and_aliases_are_left_alone() -> None:
    module = _load("refresh_image_digests")
    pinned = f"    # hand-pinned: no tag names this build\n    image: team/engine@{DIGEST}\n"
    alias = "    image: *engine\n"

    assert module.refresh_file(pinned + alias, {}) == pinned + alias


def test_a_yaml_anchor_on_an_image_keeps_its_name_when_refreshed() -> None:
    module = _load("refresh_image_digests")
    source = "    image: &engine team/engine:2.3\n    image: *engine\n"
    refreshed = module.refresh_file(source, {"team/engine:2.3": DIGEST})

    assert refreshed == (
        f"    # tag: team/engine:2.3\n    image: &engine team/engine@{DIGEST}\n    image: *engine\n"
    )
    assert module.refresh_file(refreshed, {"team/engine:2.3": DIGEST}) == refreshed


def test_every_shipped_image_is_refreshable_or_hand_pinned_with_a_reason() -> None:
    module = _load("refresh_image_digests")
    for name in module.FILES:
        content = (module.ROOT / name).read_text()
        digests: dict[str, str] = {}
        images = 0
        previous = ""
        for line in content.splitlines():
            match = module.IMAGE_LINE.match(line)
            is_stage = match is not None and match["prefix"].lstrip().startswith("COPY")
            if (
                match is not None
                and not match["image"].startswith("*")
                and not (is_stage and ":" not in match["image"] and "/" not in match["image"])
            ):
                images += 1
                note = previous.strip()
                if "@sha256:" in match["image"] and not note.startswith(module.HAND_PINNED_COMMENT):
                    assert note.startswith(module.TAG_COMMENT), f"{name}: {line.strip()}"
                    digests[note.removeprefix(module.TAG_COMMENT)] = match["image"].split("@", 1)[1]
                elif note.startswith(module.HAND_PINNED_COMMENT):
                    assert note.removeprefix(module.HAND_PINNED_COMMENT).strip(), name
                else:
                    pytest.fail(f"{name}: {line.strip()} is neither pinned nor hand-pinned")
            previous = line
        assert images, f"{name}: no image found, so nothing is checked"
        assert module.refresh_file(content, digests) == content


def test_the_digest_refresh_covers_every_file_that_pins_an_image() -> None:
    module = _load("refresh_image_digests")
    pinning = {
        path.relative_to(module.ROOT).as_posix()
        for pattern in ("compose*.y*ml", "*/Dockerfile")
        for path in module.ROOT.glob(pattern)
        if "@sha256:" in path.read_text()
    }

    assert pinning <= set(module.FILES)
