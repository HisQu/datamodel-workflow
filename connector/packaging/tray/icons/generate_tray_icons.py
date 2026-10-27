# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow==12.*"]
# ///
"""Tray icons of the DMW Connector: DMW's logo itself, its M in the state's colour (F50).

Johannes, 27 Oct: the tray icon must "not just be a circle but the logo of the DMW". So the
icon is the D-M-W monogram of frontend/public/icons/dmw-icon-256.ico without its white disc,
cropped to the letters so they fill the tray's square. Every pixel of the 256 px art is split
into its share of white, navy and gold, so the M can take the state colour while the D and W
stay DMW navy. The 16 and 32 px designs are tuned per size: strokes are thickened before
downscaling and edges sharpened after. A thin light outline keeps the navy letters apart from
a dark taskbar; on a light one it disappears.

States (Johannes's brief): green ready, amber needs you, red error, grey off. Run from the
repository root:

    uv run --no-project connector/packaging/tray/icons/generate_tray_icons.py [--preview <png>]
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

REPOSITORY = Path(__file__).resolve().parents[4]
SOURCE_ICON = REPOSITORY / "frontend" / "public" / "icons" / "dmw-icon-256.ico"
TAURI_FOLDER = Path(__file__).resolve().parents[1] / "src-tauri"
TRAY_FOLDER = TAURI_FOLDER / "icons" / "tray"

WHITE = (254, 254, 254)
NAVY = (1, 37, 94)
GOLD = (219, 154, 2)


@dataclass(frozen=True)
class State:
    name: str
    letter_colour: tuple[int, int, int]  # the M
    frame_colour: tuple[int, int, int]  # the D and W


# Amber is lighter and yellower than DMW's gold, red is a clear red, so neither reads as the
# logo's own colours; off greys the whole monogram.
STATES = [
    State("ready", (34, 160, 70), NAVY),
    State("needs-you", (245, 166, 35), NAVY),
    State("error", (220, 38, 38), NAVY),
    State("off", (156, 163, 175), (107, 114, 128)),
]


@dataclass(frozen=True)
class SizeTuning:
    thicken: int  # max-filter radius at 256 px before downscaling
    edge_low: float  # coverage below this becomes empty
    edge_high: float  # coverage above this becomes full


TUNING = {16: SizeTuning(thicken=2, edge_low=0.22, edge_high=0.62), 32: SizeTuning(thicken=2, edge_low=0.15, edge_high=0.75)}
OUTLINE = (250, 250, 250, 235)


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


def letters_square(navy: Image.Image, gold: Image.Image) -> tuple[int, int, int, int]:
    """The square around the letters, so they fill the icon instead of the disc."""
    union = ImageChops.lighter(navy, gold).point(lambda value: 255 if value > 40 else 0)
    left, top, right, bottom = union.getbbox() or (0, 0, 256, 256)
    side = max(right - left, bottom - top) + 6
    centre_x, centre_y = (left + right) // 2, (top + bottom) // 2
    return centre_x - side // 2, centre_y - side // 2, centre_x - side // 2 + side, centre_y - side // 2 + side


def tuned_mask(mask: Image.Image, square: tuple[int, int, int, int], size: int, tuning: SizeTuning) -> Image.Image:
    if tuning.thicken > 0:
        mask = mask.filter(ImageFilter.MaxFilter(2 * tuning.thicken + 1))
    small = mask.crop(square).resize((size, size), Image.BOX)

    def sharpen(value: int) -> int:
        coverage = (value / 255 - tuning.edge_low) / (tuning.edge_high - tuning.edge_low)
        coverage = max(0.0, min(1.0, coverage))
        return round(255 * coverage * coverage * (3 - 2 * coverage))

    return small.point(sharpen)


def tray_icon(state: State, size: int, navy: Image.Image, gold: Image.Image, square: tuple[int, int, int, int]) -> Image.Image:
    tuning = TUNING[size]
    frame = tuned_mask(navy, square, size, tuning)
    letter = tuned_mask(gold, square, size, tuning)
    # The outline: the letters grown by one pixel, under them.
    outline = ImageChops.lighter(frame, letter).filter(ImageFilter.MaxFilter(3))
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    for mask, colour in ((outline, OUTLINE), (frame, (*state.frame_colour, 255)), (letter, (*state.letter_colour, 255))):
        layer = Image.new("RGBA", (size, size), colour)
        layer.putalpha(ImageChops.multiply(mask, Image.new("L", (size, size), colour[3])))
        icon.alpha_composite(layer)
    return icon


def preview(icons: dict[tuple[str, int], Image.Image], art: Image.Image, path: Path) -> None:
    """Every state at 16 and 32 px, actual size and enlarged, on light and dark taskbars."""
    backgrounds = [("light", (243, 243, 243)), ("dark", (32, 32, 32))]
    zoom = {16: 6, 32: 3}
    cell, label_width, header = 120, 110, 40
    columns = [(size, name, colour) for size in (16, 32) for name, colour in backgrounds]
    rows = [state.name for state in STATES] + ["old (disc)"]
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
            icon = icons[(row, size)] if row != "old (disc)" else art.resize((size, size), Image.LANCZOS)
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
    square = letters_square(navy, gold)
    TRAY_FOLDER.mkdir(parents=True, exist_ok=True)
    for old in TRAY_FOLDER.glob("tray-*.png"):
        old.unlink()
    icons = {}
    for state in STATES:
        for size in TUNING:
            icon = tray_icon(state, size, navy, gold, square)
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
