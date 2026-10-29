import vm from "node:vm";

import { describe, expect, it } from "vitest";

import { pageScript } from "../../src/approvalPage/pageScript.js";
import { pageLanguageOf, pageTexts } from "../../src/approvalPage/pageTexts.js";

function placeholdersOf(text: string): string[] {
  return [...text.matchAll(/\{(\w+)\}/g)].map((match) => match[1] ?? "").sort();
}

describe("the PC's own page in English and German", () => {
  it("has the same keys and the same placeholders in both languages", () => {
    expect(Object.keys(pageTexts.de).sort()).toEqual(Object.keys(pageTexts.en).sort());
    for (const [key, english] of Object.entries(pageTexts.en)) {
      expect([key, placeholdersOf(pageTexts.de[key as keyof typeof pageTexts.de])]).toEqual([key, placeholdersOf(english)]);
    }
  });

  it("asks only for words it has, and its script parses", () => {
    expect(() => new vm.Script(pageScript)).not.toThrow();
    for (const [, key] of pageScript.matchAll(/\bt\("(\w+)"/g)) expect(Object.keys(pageTexts.en)).toContain(key);
  });

  it("is German when the browser's first choice is German, else English", () => {
    const acceptLanguages = ["de", "de-DE,de;q=0.9,en;q=0.8", "DE-at", "en-GB,de;q=0.9", "dk", "", undefined];
    expect(acceptLanguages.map(pageLanguageOf)).toEqual(["de", "de", "de", "en", "en", "en", "en"]);
  });
});
