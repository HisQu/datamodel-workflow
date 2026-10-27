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

/** The shape of an avatar without its exact coordinates: what a golden snapshot keeps. */
function outline({ pattern, palette, turn, shapes }: AvatarArt): string[] {
  const points = (d: string) => d.split(/[ML]/).length - 1;
  return [`${pattern} ${palette.name} ${turn}°`, ...shapes.map((shape) => `${shape.kind} ${shape.tone}${shape.kind === "line" ? ` ${shape.width}` : ""} · ${points(shape.d)} points`)];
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

/** Every page and surface colour of every theme, from the theme files themselves. */
function themeBackgrounds(): { theme: string; colour: string }[] {
  const folder = join(__dirname, "../../../theme/themes");
  return readdirSync(folder).flatMap((file) =>
    [...readFileSync(join(folder, file), "utf8").matchAll(/--app-(?:bg|surface(?:-muted|-elevated)?):\s*(#[0-9a-f]{6})/gi)].map((match) => ({ theme: file, colour: match[1] ?? "" })),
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

  it("ring the disc in a colour at least 3:1 against every theme's pages and surfaces", () => {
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
          "line pale 3.4 · 120 points",
          "line deep 1.8 · 120 points",
        ],
        [
          "stripes clay -30°",
          "line deep 2.7 · 27 points",
          "line pale 2.7 · 27 points",
          "line deep 2.7 · 27 points",
        ],
        [
          "dunes indigo -16°",
          "area pale · 29 points",
          "area soft · 29 points",
          "area deep · 29 points",
        ],
        [
          "ripples moss 56°",
          "line soft 2.6 · 48 points",
          "line pale 2.6 · 48 points",
          "line soft 2.6 · 48 points",
          "line pale 2.6 · 48 points",
          "line soft 2.6 · 48 points",
        ],
        [
          "weave blue 94°",
          "line pale 2.1 · 27 points",
          "line pale 2.1 · 27 points",
          "line pale 2.1 · 27 points",
          "line deep 2.1 · 27 points",
          "line deep 2.1 · 27 points",
          "line deep 2.1 · 27 points",
        ],
      ]
    `);
  });
});
