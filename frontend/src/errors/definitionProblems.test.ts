import { afterEach, expect, it } from "vitest";
import i18n from "../i18n";
import type { DefinitionProblem } from "../api/content/authoring/processAuthoringApi";
import { definitionProblemText } from "./definitionProblems";

/**
 * Spec: TB2-02, NFR-5: an authoring form's problem reads in the reader's language from the
 * field check that failed and its bound; a validator's English never shows, and a rule keeps
 * the sentence module B wrote for it. Fictional data only.
 */

const problem = (check: string | null, limit: number | null, message = "Tuple should have at least 1 item after validation, not 0"): DefinitionProblem => ({ path: "content.label_list.labels", message, check, limit });

afterEach(async () => { await i18n.changeLanguage("en"); });

it("says a failed field check with its bound in German and English, never the validator's English", async () => {
  await i18n.changeLanguage("de");
  expect(definitionProblemText(problem("too_short", 1), i18n.t)).toBe("Mindestens ein Eintrag.");
  expect(definitionProblemText(problem("string_too_long", 200), i18n.t)).toBe("Höchstens 200 Zeichen.");
  expect(definitionProblemText(problem("missing", null), i18n.t)).toBe("Erforderlich.");
  expect(definitionProblemText(problem("url_scheme", null), i18n.t)).toBe("Dieser Wert ist hier nicht gültig.");
  await i18n.changeLanguage("en");
  expect(definitionProblemText(problem("too_short", 3), i18n.t)).toBe("At least 3 entries.");
});

it("keeps a rule's own sentence", () => {
  expect(definitionProblemText(problem(null, null, "label keys must be unique"), i18n.t)).toBe("label keys must be unique");
});
