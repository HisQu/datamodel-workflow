/** Monaco's editor node with its input, as either input mode builds it: a text area, or EditContext's own `div`. */
export function editorNode(mode: "textarea" | "div"): { node: HTMLElement; textbox: HTMLElement } {
  const node = document.createElement("div");
  const element = document.createElement(mode);
  element.setAttribute("role", "textbox");
  node.append(document.createElement("div"), element);
  return { node, textbox: element };
}

/** Presses `key` in a source editor inside `within`, in the mode that is no text area. */
export function pressInEditor(key: string, within: HTMLElement = document.body): void {
  const { node, textbox } = editorNode("div");
  within.append(node);
  textbox.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
  node.remove();
}
