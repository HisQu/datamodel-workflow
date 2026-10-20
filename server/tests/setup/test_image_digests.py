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


def test_all_shipped_images_are_pinned_with_refreshable_tag_comments() -> None:
    module = _load("refresh_image_digests")
    for name in module.FILES:
        content = (module.ROOT / name).read_text()
        digests: dict[str, str] = {}
        previous = ""
        for line in content.splitlines():
            match = module.IMAGE_LINE.match(line)
            if match is not None and "@sha256:" in match["image"]:
                assert previous.strip().startswith(module.TAG_COMMENT)
                tag = previous.strip().removeprefix(module.TAG_COMMENT)
                digests[tag] = match["image"].split("@", 1)[1]
            previous = line
        assert digests
        assert module.refresh_file(content, digests) == content
