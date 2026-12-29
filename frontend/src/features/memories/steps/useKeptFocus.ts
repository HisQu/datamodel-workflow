import { useEffect, useRef, type FocusEvent, type RefObject } from "react";

/** What the outermost element of a step or card takes, so that focus stays in it when the control that had it goes. */
interface KeptFocus<E extends HTMLElement> {
  readonly ref: RefObject<E | null>;
  readonly tabIndex: -1;
  readonly onFocus: () => void;
  readonly onBlur: (event: FocusEvent<HTMLElement>) => void;
}

/**
 * Focus stays in a step or card whose focused control goes or is disabled, such as a button that is no longer offered:
 * it would fall to the page's body, and goes to the step itself instead. A person who left it is never fetched back.
 */
export function useKeptFocus<E extends HTMLElement>(): KeptFocus<E> {
  const step = useRef<E>(null);
  const within = useRef(false);
  // After every render: any of them may have taken the control away.
  useEffect(() => {
    if (within.current && document.activeElement === document.body) step.current?.focus({ preventScroll: true });
  });
  return {
    ref: step,
    tabIndex: -1,
    onFocus: () => {
      within.current = true;
    },
    onBlur: ({ target }) => {
      // A button disabled while it sends loses focus without the person leaving.
      within.current = target instanceof HTMLButtonElement && target.disabled;
    },
  };
}
