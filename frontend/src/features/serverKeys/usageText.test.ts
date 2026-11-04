import { expect, it } from "vitest";
import i18n from "../../i18n";
import { usageText } from "./usageText";

// Spec: the orchestrator's item of 3 Nov (multi-count lines): each count agrees with its words, and a key without a
// budget says what was used, not "of no limit calls".
it.each([
  ["en", { calls: 1, tokens: 1 }, { calls: 1, tokens: 1 }, "2026-11: 1 of 1 call, 1 of 1 token"],
  ["de", { calls: 1, tokens: 1 }, { calls: 1, tokens: 1 }, "2026-11: 1 von 1 Aufruf, 1 von 1 Token"],
  ["de", { calls: 3, tokens: 1200 }, { calls: 100, tokens: 50000 }, "2026-11: 3 von 100 Aufrufen, 1200 von 50000 Tokens"],
  ["en", { calls: 1, tokens: 2 }, { calls: null, tokens: null }, "2026-11: 1 call, 2 tokens"],
  ["de", { calls: 1, tokens: 1 }, { calls: null, tokens: null }, "2026-11: 1 Aufruf, 1 Token"],
] as const)("words a key's usage in %s: %o of %o", async (language, used, budget, expected) => {
  await i18n.loadLanguages(["en", "de"]);
  expect(usageText({ period: "2026-11", usedCalls: used.calls, usedTokens: used.tokens }, { calls: budget.calls, tokens: budget.tokens }, i18n.getFixedT(language))).toBe(expected);
});
