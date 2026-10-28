import { describe, expect, it } from "vitest";
import { isAppPath } from "./workspaceAddress";

describe("paths of this app", () => {
  it("are accepted, and nothing else", () => {
    expect(isAppPath("/ontology")).toBe(true);
    expect(isAppPath("//example.org/x")).toBe(false);
    expect(isAppPath("/\\example.org")).toBe(false);
    expect(isAppPath("https://example.org")).toBe(false);
    expect(isAppPath("javascript:alert(1)")).toBe(false);
    expect(isAppPath("/x\ny")).toBe(false);
  });
});
