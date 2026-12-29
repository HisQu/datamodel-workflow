import { useEffect, useRef, type FocusEvent, type RefObject } from "react";

/** What a step's outermost element takes, so that focus stays in the step when the control that had it goes. */
interface KeptFocus {
  readonly ref: RefObject<HTMLDivElement | null>;
  readonly tabIndex: -1;
  readonly onFocus: () => void;
  readonly onBlur: (event: FocusEvent<HTMLElement>) => void;
}

/**
 * Focus stays in a step whose focused control goes or is disabled, such as a button that is no longer offered: it
 * would fall to the page's body, and goes to the step itself instead. A person who left the step is never fetched back.
 */
export function useKeptFocus(): KeptFocus {
  const step = useRef<HTMLDivElement>(null);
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
