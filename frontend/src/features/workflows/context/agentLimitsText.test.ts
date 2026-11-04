import { expect, it } from "vitest";
import i18n from "../../../i18n";
import { agentLimitsText } from "./contextText";

// Spec: the orchestrator's item of 3 Nov (multi-count lines): an agent step's limits read in their number.
it.each([
  ["en", 1, 1, "At most 1 tool round and 1 tool run, 60 s."],
  ["de", 1, 1, "Höchstens 1 Werkzeugrunde und 1 Werkzeuglauf, 60 s."],
  ["de", 8, 20, "Höchstens 8 Werkzeugrunden und 20 Werkzeugläufe, 60 s."],
] as const)("words an agent step's limits in %s: %i rounds, %i runs", async (language, rounds, runs, expected) => {
  await i18n.loadLanguages(["en", "de"]);
  expect(agentLimitsText({ maximum_tool_rounds: rounds, maximum_tool_runs: runs, timeout_seconds: 60 }, i18n.getFixedT(language))).toBe(expected);
});
