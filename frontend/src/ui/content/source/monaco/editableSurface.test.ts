// @vitest-environment happy-dom
import { describe, expect, it } from "vitest";
import { markEditableSurface } from "./editableSurface";

/** Monaco's editor node, as either input mode builds it. */
function editorNode(textbox: "textarea" | "div"): { node: HTMLElement; textbox: HTMLElement } {
  const node = document.createElement("div");
  const element = document.createElement(textbox);
  element.setAttribute("role", "textbox");
  node.append(document.createElement("div"), element);
  return { node, textbox: element };
}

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
