import { useEffect, type KeyboardEvent, type RefObject } from "react";

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"]), [contenteditable="true"]';

/**
 * While a modal is open: focus moves into it, everything else on the page is inert (not
 * focusable, not read, not clickable), and when it closes focus returns to what opened it.
 * Nested modals stack: each one only releases what it made inert itself.
 */
export function useModalFocus(overlay: RefObject<HTMLElement | null>, dialog: RefObject<HTMLElement | null>): void {
  useEffect(() => {
    const opener = document.activeElement;
    const own = overlay.current;
    const madeInert = [...document.body.children].filter(
      (element): element is HTMLElement => element instanceof HTMLElement && element !== own && !element.inert,
    );
    for (const element of madeInert) element.inert = true;
    dialog.current?.focus();
    return () => {
      for (const element of madeInert) element.inert = false;
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
  }, [overlay, dialog]);
}

/** Keeps Tab and Shift+Tab inside the dialog: past the last control is the first again. */
export function trapTab(event: KeyboardEvent<HTMLElement>): void {
  if (event.key !== "Tab") return;
  const focusable = [...event.currentTarget.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((element) => !element.closest("[inert]"));
  const first = focusable[0];
  const last = focusable.at(-1);
  if (first === undefined || last === undefined) {
    event.preventDefault();
    return;
  }
  const active = document.activeElement;
  if (event.shiftKey && (active === first || active === event.currentTarget)) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && active === last) {
    event.preventDefault();
    first.focus();
  }
}
