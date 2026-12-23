// @vitest-environment happy-dom
// Spec: curation-ui.md CU-8: "Keys never fire inside text fields", in every browser: Chromium gives the source editor
// an input that is no text area and not contenteditable (#356).
import { expect, it } from "vitest";
import { editorNode } from "./content/source/monaco/editorInput.test.fixture";
import { isTypingTarget } from "./typingTarget";

const element = (html: string): Element => {
  const host = document.createElement("div");
  host.innerHTML = html;
  const found = host.querySelector("[data-target]") ?? host.firstElementChild;
  if (found === null) throw new Error("no element");
  return found;
};
const editor = (mode: "textarea" | "div", readOnly: boolean) => {
  const { textbox } = editorNode(mode);
  if (readOnly) textbox.setAttribute(mode === "textarea" ? "readonly" : "aria-readonly", "true");
  return textbox;
};

it.each<[string, () => EventTarget | null, boolean]>([
  ["an input", () => element("<input>"), true],
  ["a text area", () => element("<textarea></textarea>"), true],
  ["a select", () => element("<select></select>"), true],
  ["an editable element's child", () => element("<p contenteditable='true'><b data-target></b></p>"), true],
  ["the editor as a text area", () => editor("textarea", false), true],
  ["the editor as EditContext", () => editor("div", false), true],
  ["a read-only editor as a text area", () => editor("textarea", true), true],
  ["a read-only editor as EditContext", () => editor("div", true), true],
  ["a button", () => element("<button></button>"), false],
  ["an element made not editable", () => element("<p contenteditable='false'></p>"), false],
  ["the editor's frame around its input", () => editorNode("div").node, false],
  ["the page's body", () => document.body, false],
  ["the window", () => window, false],
  ["nothing", () => null, false],
])("knows whether a key at %s is typed text", (_name, target, typed) => {
  expect(isTypingTarget(target())).toBe(typed);
});
