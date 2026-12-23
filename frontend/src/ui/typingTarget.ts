/**
 * Whether a key pressed at `target` is typed text, so that no key of the page may act on it. That holds in a field, in
 * an editable element and in the source editor, a read-only one too: its keys move its caret, and where its input is a
 * text area it always counted. It says nothing about which keys act anyway, as Escape does in a review, nor what else
 * owns a key.
 */
export function isTypingTarget(target: EventTarget | null): boolean {
  return typeof Element !== "undefined" && target instanceof Element && target.closest(TYPING_SELECTOR) !== null;
}

// The source editor's input is the element with the textbox role in both its input modes (`editableSurface.ts`).
const TYPING_SELECTOR = 'input, textarea, select, [contenteditable]:not([contenteditable="false"]), [role="textbox"]';
