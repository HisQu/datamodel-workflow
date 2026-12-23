import { expect, it } from "vitest";
import i18n from "../../../i18n";
import { cardLine } from "./contextText";
import type { StepContext, ToolContext } from "./stepContext";

const tool = (modelUse: ToolContext["modelUse"], timeoutSeconds: number | null): StepContext => ({
  reads: [],
  writes: [],
  agent: null,
  tool: {
    tool: "fictional_tool",
    builtIn: true,
    modelUse,
    model: null,
    runtime: null,
    limits: { timeoutSeconds, memoryMegabytes: null, outputMegabytes: null },
  },
});

// Spec: Johannes, 4 Nov 15:13 ("llm slop ... like kein embedding modell") and the orchestrator's answer of 15:30: the
// context lens's tool card keeps only the time limit; no embedding words, whatever the tool's model use.
// A tool card without a time limit gets no line.
it.each([
  ["none", 30, "Zeitlimit 30 s", "Timeout 30 s"],
  ["embedding", 30, "Zeitlimit 30 s", "Timeout 30 s"],
  [null, 30, "Zeitlimit 30 s", "Timeout 30 s"],
  ["none", null, null, null],
] as const)(
  "gives a tool card its time limit only, model use %s, limit %s",
  async (modelUse, limit, german, english) => {
    await i18n.loadLanguages(["en", "de"]);
    expect(cardLine(tool(modelUse, limit), i18n.getFixedT("de"), "de")).toBe(german);
    expect(cardLine(tool(modelUse, limit), i18n.getFixedT("en"), "en")).toBe(english);
  },
);
