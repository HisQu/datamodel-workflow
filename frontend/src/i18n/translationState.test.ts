import { expect, it } from "vitest";
import { translationState } from "./translationState";

const hash = (text: string) => `#${text}`;

it("names stale, untranslated, and recorded sources whose text is gone", () => {
  const english = new Map([
    ["kept", "Kept"],
    ["changed", "Changed now"],
    ["new", "New"],
  ]);
  const german = new Map([
    ["kept", "Behalten"],
    ["changed", "Geändert"],
    ["new", "Neu"],
  ]);
  const sources = new Map([
    ["kept", "#Kept"],
    ["changed", "#Changed"],
    ["removed", "#Removed"],
  ]);
  expect(translationState(english, german, sources, hash)).toEqual({
    stale: ["changed"],
    untranslated: ["new"],
    gone: ["removed"],
  });
});
