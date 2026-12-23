// @vitest-environment happy-dom
import { describe, expect, it } from "vitest";
import { markEditableSurface } from "./editableSurface";
import { editorNode } from "./editorInput.test.fixture";

describe.each(["textarea", "div"] as const)("markEditableSurface on a %s textbox", (kind) => {
  it("marks it invalid and described by the message, then clears both", () => {
    const { node, textbox } = editorNode(kind);
    markEditableSurface(node, "fictional-error");
    expect(textbox.getAttribute("aria-invalid")).toBe("true");
    expect(textbox.getAttribute("aria-describedby")).toBe("fictional-error");
    markEditableSurface(node, undefined);
    expect(textbox.hasAttribute("aria-invalid")).toBe(false);
    expect(textbox.hasAttribute("aria-describedby")).toBe(false);
  });
});
