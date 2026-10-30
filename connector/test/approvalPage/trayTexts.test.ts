import { expect, it } from "vitest";

import words from "../../src/locales/tray.json" with { type: "json" };

// Spec: locale keys and placeholders are structure; German must preserve every action and value.
it("keeps the tray's English and German keys and placeholders in step", () => {
  expect(Object.keys(words.de).sort()).toEqual(Object.keys(words.en).sort());
  for (const key of Object.keys(words.en) as (keyof typeof words.en)[]) {
    const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((match) => match[1]).sort();
    expect(placeholders(words.de[key])).toEqual(placeholders(words.en[key]));
  }
  expect(words.de.serverForgotPc).toBe("Der Server kennt diesen PC nicht mehr");
});
