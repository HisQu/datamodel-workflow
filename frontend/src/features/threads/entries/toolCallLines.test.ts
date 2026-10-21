import { describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import { callLine } from "./toolCallLines";
import { toolCall } from "./toolCallFixtures";

describe("tool call lines", () => {
  const en = i18n.getFixedT("en");
  const de = i18n.getFixedT("de");

  it("uses the tool-provided line in English and German", () => {
    const { payload } = toolCall(1, { summary: { en: "Read fictional items", de: "Fiktive Einträge gelesen" } });
    expect(callLine(payload, "en-US", en)).toBe("Read fictional items");
    expect(callLine(payload, "de-DE", de)).toBe("Fiktive Einträge gelesen");
  });
  it("uses recorded failure details before the summary", () => {
    const { payload } = toolCall(1, { outcome: "tool_error", result_summary: { problem: { detail: "Fictional failure" } }, summary: { en: "Unused", de: "Unbenutzt" } });
    expect(callLine(payload, "en", en)).toBe("fictional_tool failed: Fictional failure");
    expect(callLine(payload, "de", de)).toBe("fictional_tool fehlgeschlagen: Fictional failure");
  });
  it("falls back to the outcome for absent or non-string failure details", () => {
    for (const result_summary of [{}, { problem: { detail: 2 } }]) {
      expect(callLine(toolCall(1, { outcome: "tool_error", result_summary }).payload, "en", en)).toBe("fictional_tool failed: tool_error");
    }
  });
  it("uses a generic localized fallback without tool-specific rules", () => {
    expect(callLine(toolCall(1).payload, "en", en)).toBe("Called fictional_tool");
    expect(callLine(toolCall(1, { summary: null }).payload, "de", de)).toBe("fictional_tool aufgerufen");
  });
});
