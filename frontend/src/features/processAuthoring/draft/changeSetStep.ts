import { createContext } from "react";

/**
 * A form shown as a Thread step's view (ADR-0031 D2): the "Edit an item" step waits for the
 * change set the person saves. `AddToChangeSet`, the end of every form, hands the change set
 * it saved to `answer`, so saving the form answers the step; the forms themselves don't know
 * where they are shown.
 */
export interface ChangeSetStep {
  /** Answers the step with the change set the form saved into; it rejects if the step refused it. */
  readonly answer: (changeSetId: string) => Promise<void>;
}

/** `null` outside a step: the form only saves, as on its own page. */
export const ChangeSetStepContext = createContext<ChangeSetStep | null>(null);
