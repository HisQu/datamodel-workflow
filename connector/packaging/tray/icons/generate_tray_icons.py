# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow==12.*"]
# ///
"""Tray and app icons of the DMW Connector, derived from DMW's own symbol (F50).

Source: frontend/public/icons/dmw-icon-256.ico (navy D and W, gold M, white disc). Every pixel
of the 256 px art is split into its share of white, navy and gold, so the M can take the state
colour while the D and W stay DMW's. The 16 and 32 px icons are tuned per size: strokes are
thickened before downscaling and edges sharpened after, and the badges (the second cue beside
colour) are drawn pixel by pixel. Run from the repository root:

    uv run --no-project connector/packaging/tray/icons/generate_tray_icons.py [--preview <png>]
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

REPOSITORY = Path(__file__).resolve().parents[4]
SOURCE_ICON = REPOSITORY / "frontend" / "public" / "icons" / "dmw-icon-256.ico"
TAURI_FOLDER = Path(__file__).resolve().parents[1] / "src-tauri"
TRAY_FOLDER = TAURI_FOLDER / "icons" / "tray"

WHITE = (254, 254, 254)
NAVY = (1, 37, 94)
GOLD = (219, 154, 2)
DIMMED_NAVY = (107, 114, 128)


@dataclass(frozen=True)
class State:
    name: str
    letter_colour: tuple[int, int, int]  # the M
    frame_colour: tuple[int, int, int]  # the D and W
    badge: str | None  # glyph name, or None for no badge
    badge_colour: tuple[int, int, int] = (0, 0, 0)


# Ready keeps a calm green, needs attention a red-orange that can't be taken for DMW's gold.
STATES = [
    State("starting", GOLD, NAVY, None),
    State("ready", (43, 147, 72), NAVY, None),
    State("working", (28, 100, 209), NAVY, "dots", (28, 100, 209)),
    State("attention", (217, 72, 15), NAVY, "exclamation", (217, 72, 15)),
    State("offline", (156, 163, 175), DIMMED_NAVY, "bar", (75, 85, 99)),
    State("paused", (156, 163, 175), DIMMED_NAVY, "pause", (75, 85, 99)),
]


@dataclass(frozen=True)
class SizeTuning:
    thicken: int  # max-filter radius at 256 px before downscaling
    edge_low: float  # coverage below this becomes empty
    edge_high: float  # coverage above this becomes full
    badge: int  # badge diameter in pixels, without its white ring


TUNING = {16: SizeTuning(thicken=1, edge_low=0.25, edge_high=0.6, badge=7), 32: SizeTuning(thicken=2, edge_low=0.12, edge_high=0.78, badge=13)}

# Badge glyphs, hand-drawn per size: "#" is a white pixel on the badge colour.
GLYPHS = {
    7: {
        "exclamation": ["...#...", "...#...", "...#...", "...#...", ".......", "...#...", "......."],
        "bar": [".......", ".......", ".......", ".#####.", ".......", ".......", "......."],
        "pause": [".......", "..#.#..", "..#.#..", "..#.#..", "..#.#..", "..#.#..", "......."],
        "dots": [".......", ".......", ".......", ".#.#.#.", ".......", ".......", "......."],
    },
    13: {
        "exclamation": [
            ".............", "......##.....", ".....###.....", ".....###.....", ".....###.....", ".....###.....",
            "......#......", "......#......", ".............", ".....###.....", ".....###.....", ".............", ".............",
        ],
        "bar": [
            ".............", ".............", ".............", ".............", ".............", "..#########..",
            "..#########..", ".............", ".............", ".............", ".............", ".............", ".............",
        ],
        "pause": [
            ".............", ".............", "....##.##....", "....##.##....", "....##.##....", "....##.##....",
            "....##.##....", "....##.##....", "....##.##....", ".............", ".............", ".............", ".............",
        ],
        "dots": [
            ".............", ".............", ".............", ".............", ".............", "..##.##.##...",
            "..##.##.##...", ".............", ".............", ".............", ".............", ".............", ".............",
        ],
    },
}


def source_art() -> Image.Image:
    art = Image.open(SOURCE_ICON)
    art.size = (256, 256)  # the largest frame of the multi-size icon
    return art.convert("RGBA")


def element_masks(art: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Navy and gold coverage (L images) from each pixel's mix of white, navy and gold."""
    navy_axis = [n - w for n, w in zip(NAVY, WHITE)]
    gold_axis = [g - w for g, w in zip(GOLD, WHITE)]
    nn = sum(a * a for a in navy_axis)
    gg = sum(a * a for a in gold_axis)
    ng = sum(a * b for a, b in zip(navy_axis, gold_axis))
    determinant = nn * gg - ng * ng
    navy_values, gold_values = [], []
    for red, green, blue, alpha in art.get_flattened_data():
        offset = (red - WHITE[0], green - WHITE[1], blue - WHITE[2])
        on_navy = sum(a * b for a, b in zip(offset, navy_axis))
        on_gold = sum(a * b for a, b in zip(offset, gold_axis))
        navy_share = max(0.0, min(1.0, (on_navy * gg - on_gold * ng) / determinant))
        gold_share = max(0.0, min(1.0, (on_gold * nn - on_navy * ng) / determinant))
        navy_values.append(round(255 * navy_share * alpha / 255))
        gold_values.append(round(255 * gold_share * alpha / 255))
    navy, gold = Image.new("L", art.size), Image.new("L", art.size)
    navy.putdata(navy_values)
    gold.putdata(gold_values)
    return navy, gold


def tuned_mask(mask: Image.Image, size: int, tuning: SizeTuning) -> Image.Image:
    if tuning.thicken > 0:
        mask = mask.filter(ImageFilter.MaxFilter(2 * tuning.thicken + 1))
    small = mask.resize((size, size), Image.BOX)

    def sharpen(value: int) -> int:
        coverage = (value / 255 - tuning.edge_low) / (tuning.edge_high - tuning.edge_low)
        coverage = max(0.0, min(1.0, coverage))
        return round(255 * coverage * coverage * (3 - 2 * coverage))

    return small.point(sharpen)


def disc(size: int) -> Image.Image:
    """The white disc with a faint outline, so it holds on light taskbars too."""
    scale = 8
    big = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    draw.ellipse((0, 0, size * scale - 1, size * scale - 1), fill=(60, 64, 72, 80))
    draw.ellipse((scale, scale, size * scale - 1 - scale, size * scale - 1 - scale), fill=(*WHITE, 255))
    return big.resize((size, size), Image.LANCZOS)


def badge(state: State, size: int, tuning: SizeTuning) -> tuple[Image.Image, tuple[int, int]]:
    diameter = tuning.badge
    ring = diameter + 2
    image = Image.new("RGBA", (ring, ring), (0, 0, 0, 0))
    scale = 8
    big = Image.new("RGBA", (ring * scale, ring * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    draw.ellipse((0, 0, ring * scale - 1, ring * scale - 1), fill=(*WHITE, 255))
    draw.ellipse((scale, scale, ring * scale - 1 - scale, ring * scale - 1 - scale), fill=(*state.badge_colour, 255))
    image.alpha_composite(big.resize((ring, ring), Image.LANCZOS))
    for row, line in enumerate(GLYPHS[diameter][state.badge]):
        for column, cell in enumerate(line):
            if cell == "#":
                image.putpixel((column + 1, row + 1), (*WHITE, 255))
    return image, (size - ring, size - ring)


def tray_icon(state: State, size: int, navy: Image.Image, gold: Image.Image) -> Image.Image:
    tuning = TUNING[size]
    icon = disc(size)
    for mask, colour in ((tuned_mask(navy, size, tuning), state.frame_colour), (tuned_mask(gold, size, tuning), state.letter_colour)):
        layer = Image.new("RGBA", (size, size), (*colour, 255))
        layer.putalpha(mask)
        icon.alpha_composite(layer)
    if state.badge is not None:
        badge_image, position = badge(state, size, tuning)
        icon.alpha_composite(badge_image, position)
    return icon


def preview(icons: dict[tuple[str, int], Image.Image], art: Image.Image, path: Path) -> None:
    """Every state at 16 and 32 px, actual size and enlarged, on light and dark taskbars."""
    backgrounds = [("light", (243, 243, 243)), ("dark", (32, 32, 32))]
    zoom = {16: 6, 32: 3}
    cell, label_width, header = 120, 110, 40
    columns = [(size, name, colour) for size in (16, 32) for name, colour in backgrounds]
    rows = [state.name for state in STATES] + ["plain downscale"]
    sheet = Image.new("RGB", (label_width + cell * len(columns), header + cell * len(rows)), (255, 255, 255))
    draw = ImageDraw.Draw(sheet)
    for index, (size, name, _) in enumerate(columns):
        draw.text((label_width + index * cell + 8, 12), f"{size} px, {name}", fill=(0, 0, 0))
    for row_index, row in enumerate(rows):
        top = header + row_index * cell
        draw.text((8, top + cell // 2 - 6), row, fill=(0, 0, 0))
        for index, (size, _, colour) in enumerate(columns):
            left = label_width + index * cell
            draw.rectangle((left, top, left + cell - 2, top + cell - 2), fill=colour)
            icon = icons[(row, size)] if row != "plain downscale" else art.resize((size, size), Image.LANCZOS)
            sheet.paste(icon, (left + 8, top + 8), icon)
            enlarged = icon.resize((size * zoom[size], size * zoom[size]), Image.NEAREST)
            sheet.paste(enlarged, (left + cell - 2 - 8 - enlarged.width, top + cell - 2 - 8 - enlarged.height), enlarged)
    sheet.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--preview", type=Path, help="also write a preview sheet to this PNG")
    arguments = parser.parse_args()

    art = source_art()
    navy, gold = element_masks(art)
    TRAY_FOLDER.mkdir(parents=True, exist_ok=True)
    icons = {}
    for state in STATES:
        for size in TUNING:
            icon = tray_icon(state, size, navy, gold)
            icon.save(TRAY_FOLDER / f"tray-{state.name}-{size}.png")
            icons[(state.name, size)] = icon
    # The installer and executable use the source .ico itself (tauri.conf.json); Tauri also
    # needs a PNG of it.
    art.save(TAURI_FOLDER / "icons" / "icon.png")
    if arguments.preview is not None:
        preview(icons, art, arguments.preview)
    print(f"wrote {len(icons)} tray icons to {TRAY_FOLDER}")


if __name__ == "__main__":
    main()
