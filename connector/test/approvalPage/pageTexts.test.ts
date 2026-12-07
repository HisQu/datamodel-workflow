import vm from "node:vm";

import { describe, expect, it } from "vitest";

import { pageScript } from "../../src/approvalPage/pageScript.js";
import { pageLanguageOf, pageTexts } from "../../src/approvalPage/pageTexts.js";

describe("the PC's own page in English and German", () => {
  // Same keys and placeholders in both languages, and DMW's copy rules: frontend/scripts/copyRules.mjs.
  it("asks only for words it has, and its script parses", () => {
    expect(() => new vm.Script(pageScript)).not.toThrow();
    for (const [, key] of pageScript.matchAll(/\bt\("(\w+)"/g)) expect(Object.keys(pageTexts.en)).toContain(key);
  });

  it("is German when the browser's first choice is German, else English", () => {
    const acceptLanguages = ["de", "de-DE,de;q=0.9,en;q=0.8", "DE-at", "en-GB,de;q=0.9", "dk", "", undefined];
    expect(acceptLanguages.map(pageLanguageOf)).toEqual(["de", "de", "de", "en", "en", "en", "en"]);
  });
});
