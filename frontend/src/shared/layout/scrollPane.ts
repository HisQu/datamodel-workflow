/**
 * The nearest ancestor of `element` that scrolls vertically: the pane it is seen and scrolled in, which a sticky part
 * inside it stays in view in; `null` when only the window scrolls it.
 */
export function scrollPaneOf(element: Element): HTMLElement | null {
  for (let node = element.parentElement; node !== null; node = node.parentElement) {
    const overflow = getComputedStyle(node).overflowY;
    if (overflow === "auto" || overflow === "scroll") return node;
  }
  return null;
}
