import { expect, it } from "vitest";
import i18n from "../../../i18n";
import { cardLine } from "./contextText";
import type { StepContext, ToolContext } from "./stepContext";

const tool = (modelUse: ToolContext["modelUse"], timeoutSeconds: number | null): StepContext => ({
  reads: [],
  writes: [],
  agent: null,
  tool: { tool: "fictional_tool", builtIn: true, modelUse, model: null, runtime: null, limits: { timeoutSeconds, memoryMegabytes: null, outputMegabytes: null } },
});

// Spec: Johannes, 4 Nov 15:13 ("llm slop ... like kein embedding modell") and the orchestrator's answer of 15:30: the
// context lens's tool card keeps only the time limit; no embedding words, whatever the tool's model use.
it.each(["none", "embedding", null] as const)("gives a tool card its time limit only, model use %s", async (modelUse) => {
  await i18n.loadLanguages(["en", "de"]);
  expect(cardLine(tool(modelUse, 30), i18n.getFixedT("de"), "de")).toBe("Zeitlimit 30 s");
  expect(cardLine(tool(modelUse, 30), i18n.getFixedT("en"), "en")).toBe("Timeout 30 s");
});

it("gives a tool card without a time limit no line", () => {
  expect(cardLine(tool("none", null), i18n.getFixedT("de"), "de")).toBeNull();
});
