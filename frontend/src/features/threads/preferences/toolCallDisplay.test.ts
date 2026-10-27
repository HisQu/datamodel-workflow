import { afterEach, describe, expect, it, vi } from "vitest";

async function store(value: string | null = null) {
  vi.resetModules();
  const getItem = vi.fn(() => value);
  const setItem = vi.fn();
  vi.stubGlobal("window", { localStorage: { getItem, setItem } });
  const preferences = await import("./toolCallDisplay");
  return { ...preferences, setItem };
}
afterEach(() => { vi.unstubAllGlobals(); });

describe("tool call display preferences", () => {
  it("defaults to condensed when absent", async () => {
    expect((await store()).getToolCallDisplay()).toBe("condensed");
  });
  it("reads stored choices and rejects unknown values", async () => {
    expect((await store("detailed")).getToolCallDisplay()).toBe("detailed");
    expect((await store("unknown")).getToolCallDisplay()).toBe("condensed");
  });
  it("persists the profile choice", async () => {
    const preferences = await store();
    preferences.setToolCallDisplay("hidden");
    expect(preferences.setItem).toHaveBeenCalledWith(preferences.TOOL_CALL_DISPLAY_STORAGE_KEY, "hidden");
    expect(preferences.getToolCallDisplay()).toBe("hidden");
  });
});
