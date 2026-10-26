/**
 * Marks Monaco's editable element invalid and described by the message `errorId` names, or
 * clears both. Monaco has no option for either; its editable element is the one with the
 * textbox role, in both its input modes (text area and EditContext).
 */
export function markEditableSurface(editorNode: HTMLElement | null, errorId: string | undefined): void {
  const textbox = editorNode?.querySelector('[role="textbox"]');
  if (textbox === null || textbox === undefined) return;
  if (errorId === undefined) {
    textbox.removeAttribute("aria-invalid");
    textbox.removeAttribute("aria-describedby");
  } else {
    textbox.setAttribute("aria-invalid", "true");
    textbox.setAttribute("aria-describedby", errorId);
  }
}
