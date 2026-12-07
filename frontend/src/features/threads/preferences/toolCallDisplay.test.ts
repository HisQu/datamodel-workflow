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
  it("reads stored choices and rejects unknown values", async () => {
    expect((await store("detailed")).getToolCallDisplay()).toBe("detailed");
    expect((await store("unknown")).getToolCallDisplay()).toBe("condensed");
    // defaults to condensed when absent.
    expect((await store()).getToolCallDisplay()).toBe("condensed");
  });
});
