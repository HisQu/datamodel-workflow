import type { TFunction } from "i18next";
import { expect, it } from "vitest";
import englishAuthoring from "../../../i18n/locales/en/authoring.json";
import { changeSetName } from "./saveWording";

const t = ((key: string) =>
  key === "authoring.changeSet.unnamed" ? englishAuthoring.changeSet.unnamed : key) as unknown as TFunction;

// Spec: E3 findings (25 Nov): a change set's default title never ends in a colon with no name after it;
// an item not yet named is called "unnamed" there, and a named one keeps its name without the spaces around it.
it("names an item in its change set's title, and calls one not yet named unnamed", () => {
  expect(changeSetName(t, "")).toBe("unnamed");
  expect(changeSetName(t, "   ")).toBe("unnamed");
  expect(changeSetName(t, " Straße lesen ")).toBe("Straße lesen");
});
