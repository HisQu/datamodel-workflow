import { expect, it } from "vitest";
import i18n from "../../i18n";
import { memberName } from "./useMemberNames";

const STRANGER = "0192f0e2-cccc-7000-8000-0000001234ef";

// Spec: docs/vocabulary-review-2026-11-03.md row 15, decided 3 Nov: a person DMW can't name reads "Unknown person",
// never a piece of their user ID ("Someone (…1234ef)").
it.each([
  ["en", "Unknown person"],
  ["de", "Unbekannte Person"],
])("names someone not among the members without their ID (%s)", async (language, words) => {
  await i18n.loadLanguages(["en", "de"]);
  const t = i18n.getFixedT(language);
  const named = memberName(STRANGER, { currentUserId: "viewer", names: new Map([["member", "Anna Fiktiv"]]) }, t);
  expect(named).toBe(words);
  expect(memberName("member", { currentUserId: "viewer", names: new Map([["member", "Anna Fiktiv"]]) }, t)).toBe(
    "Anna Fiktiv",
  );
});
