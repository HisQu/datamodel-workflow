import { expect, it } from "vitest";
import i18n from "../../../i18n";
import { regressedText } from "./regressedText";

const ITEM_CHECK = "01a153ae-35c1-736a-b530-cda0bef236e7@5167b4d79e4e258da74ca32ab4fe3a69452c859d";

// Spec: the orchestrator's item 3 of 3 Nov, row 15 of the vocabulary review: the conflicts panel never names a check
// by its ID. An item's check reads by the item, which the row already names; a model check by its kind.
it.each([
  ["en", "consistency", false, "The check “Consistency” passed before and fails now."],
  ["de", "consistency", false, "Die Prüfung „Konsistenz“ war erfolgreich und schlägt jetzt fehl."],
  ["de", "unsatisfiable_classes", false, "Die Prüfung „Unerfüllbare Klassen“ war erfolgreich und schlägt jetzt fehl."],
  ["en", ITEM_CHECK, true, "Its check passed before and fails now."],
  ["de", ITEM_CHECK, true, "Die Prüfung dazu war erfolgreich und schlägt jetzt fehl."],
  ["de", ITEM_CHECK, false, "Eine Prüfung war erfolgreich und schlägt jetzt fehl."],
] as const)("names a regressed check without its ID (%s, %s)", async (language, checkId, hasItem, expected) => {
  await i18n.loadLanguages(["en", "de"]);
  const text = regressedText({ checkId, hasItem }, i18n.getFixedT(language));
  expect(text).toBe(expected);
  expect(text).not.toContain(ITEM_CHECK);
});
