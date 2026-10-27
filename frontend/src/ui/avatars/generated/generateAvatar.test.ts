import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { AVATAR_PALETTES } from "./avatarPalettes";
import { AVATAR_PATTERNS } from "./avatarPatterns";
import GeneratedAvatar from "./GeneratedAvatar";
import { generateAvatar, type AvatarArt } from "./generateAvatar";

const accountId = (index: number) => `0192f3a1-7c00-7000-8000-${(0x1000 + index * 7919).toString(16).padStart(12, "0")}`;

/** The shape of an avatar, not every byte: what a golden snapshot keeps. Each shape keeps
 * its point count and three of its points, rounded to whole units. */
function outline({ pattern, palette, turn, shapes }: AvatarArt): string[] {
  const sketch = (d: string) => {
    const points = d.split(/[MLZ]/).filter((step) => step !== "").map((step) => step.split(" ").map((value) => Math.round(Number(value))).join(","));
    const samples = [0, 1 / 3, 2 / 3].map((share) => points[Math.floor(share * points.length)]);
    return `${points.length} points ${samples.join(" ")}`;
  };
  return [`${pattern} ${palette.name} ${turn}°`, ...shapes.map((shape) => `${shape.kind} ${shape.tone}${shape.kind === "line" ? ` ${shape.width}` : ""} · ${sketch(shape.d)}`)];
}

function luminance(hex: string): number {
  const [red, green, blue] = [1, 3, 5].map((start) => {
    const channel = parseInt(hex.slice(start, start + 2), 16) / 255;
    return channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * (red ?? 0) + 0.7152 * (green ?? 0) + 0.0722 * (blue ?? 0);
}

function contrast(one: string, other: string): number {
  const [light, dark] = [luminance(one), luminance(other)].sort((left, right) => right - left);
  return ((light ?? 0) + 0.05) / ((dark ?? 0) + 0.05);
}

/**
 * What an avatar sits on in every theme, from the theme files themselves: the pages and
 * surfaces, and on the top bar the ring in the bar's text colour (components.css).
 */
function themeBackgrounds(): { theme: string; colour: string }[] {
  const folder = join(__dirname, "../../../theme/themes");
  return readdirSync(folder).flatMap((file) =>
    [...readFileSync(join(folder, file), "utf8").matchAll(/--app-(?:bg|surface(?:-muted|-elevated)?|text-inverse):\s*(#[0-9a-f]{6})/gi)].map((match) => ({ theme: file, colour: match[1] ?? "" })),
  );
}

describe("generated avatars", () => {
  it("draw the same picture for the same seed, every time", () => {
    for (const seed of [accountId(0), accountId(1), "Ada Curator"]) {
      expect(generateAvatar(seed)).toEqual(generateAvatar(seed));
      const markup = () => renderToStaticMarkup(createElement(GeneratedAvatar, { seed }));
      expect(markup()).toBe(markup());
    }
  });

  it("differ between accounts and use every pattern and palette", () => {
    const arts = Array.from({ length: 300 }, (_, index) => generateAvatar(accountId(index)));
    expect(new Set(arts.map((art) => JSON.stringify(art))).size).toBe(arts.length);
    expect(new Set(arts.map((art) => art.pattern))).toEqual(new Set(AVATAR_PATTERNS.map((pattern) => pattern.name)));
    expect(new Set(arts.map((art) => art.palette.name))).toEqual(new Set(AVATAR_PALETTES.map((palette) => palette.name)));
  });

  it("ring the disc in a colour at least 3:1 against every theme's pages, surfaces and top-bar ring", () => {
    const backgrounds = themeBackgrounds();
    expect(new Set(backgrounds.map((background) => background.theme)).size).toBeGreaterThanOrEqual(4);
    for (const palette of AVATAR_PALETTES) {
      for (const background of backgrounds) {
        expect(contrast(palette.ground, background.colour), `${palette.name} on ${background.theme} ${background.colour}`).toBeGreaterThanOrEqual(3);
      }
    }
  });

  it("keep the shape of each pattern", () => {
    expect([0, 1, 8, 9, 11].map((index) => outline(generateAvatar(accountId(index))))).toMatchInlineSnapshot(`
      [
        [
          "ribbon clay 58°",
          "line pale 3.4 · 120 points 16,16 8,16 24,16",
          "line deep 1.8 · 120 points 16,16 8,16 24,16",
        ],
        [
          "stripes clay -30°",
          "line deep 2.7 · 27 points -10,4 8,3 26,6",
          "line pale 2.7 · 27 points -10,14 8,16 26,17",
          "line deep 2.7 · 27 points -10,27 8,29 26,31",
        ],
        [
          "dunes indigo -16°",
          "area pale · 29 points -10,8 8,11 28,8",
          "area soft · 29 points -10,15 8,18 28,15",
          "area deep · 29 points -10,22 8,23 28,25",
        ],
        [
          "ripples moss 56°",
          "line soft 2.6 · 48 points 25,12 17,17 17,7",
          "line pale 2.6 · 48 points 31,12 14,22 14,2",
          "line soft 2.6 · 48 points 37,12 11,26 11,-3",
          "line pale 2.6 · 48 points 42,12 9,31 9,-7",
          "line soft 2.6 · 48 points 47,12 6,35 6,-12",
        ],
        [
          "weave blue 94°",
          "line pale 2.1 · 27 points -10,4 8,7 26,4",
          "line pale 2.1 · 27 points -10,17 8,15 26,17",
          "line pale 2.1 · 27 points -10,27 8,28 26,25",
          "line deep 2.1 · 27 points 33,-6 28,12 24,29",
          "line deep 2.1 · 27 points 26,-8 20,9 12,25",
          "line deep 2.1 · 27 points 13,-12 8,5 4,23",
        ],
      ]
    `);
  });
});
