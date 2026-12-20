import { createInstance } from "i18next";
import { expect, it } from "vitest";
import en from "../../../i18n/locales/en/data.json";
import de from "../../../i18n/locales/de/data.json";
import { unitProgress } from "./unitProgress";

const progressIn = async (language: "en" | "de", data: object) => {
  const i18n = createInstance();
  await i18n.init({ lng: language, resources: { [language]: { translation: { data } } } });
  return (judged: object, units: object) => unitProgress(i18n.t, judged, units);
};

// Spec: #293 item 3, from the reading round's picture review: no "0 of 0 mentions" beside cards that show none to judge;
// English says "statements" as everywhere else (docs/vocabulary-review-2026-11-03.md, row 9: Statements / Aussagen).
it.each([
  ["en", en, "Judged: 1 of 4 entities, 0 of 1 statement"],
  ["de", de, "Beurteilt: 1 von 4 Entitäten, 0 von 1 Aussage"],
] as const)("counts only the kinds a document has, in %s", async (language, data, expected) => {
  const progress = await progressIn(language, data);
  expect(progress({ entity: 1 }, { entity: 4, mention: 0, claim: 1 })).toBe(expected);
});

it("says nothing for a document with nothing to judge, such as an erased result", async () => {
  const progress = await progressIn("en", en);
  expect(progress({}, {})).toBeNull();
});

it("names every kind a document has, statements included", async () => {
  const progress = await progressIn("en", en);
  expect(progress({ entity: 2, mention: 3, claim: 1 }, { entity: 2, mention: 5, claim: 2 })).toBe(
    "Judged: 2 of 2 entities, 3 of 5 mentions, 1 of 2 statements",
  );
});
