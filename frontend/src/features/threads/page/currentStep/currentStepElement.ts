/** The current step's place on the Thread page: what "Return to failed step" brings into view (OW-08). */
export const CURRENT_STEP_ELEMENT_ID = "thread-current-step";

/** Brings the current step into view, where a failed step is run again with its inputs. */
export function showCurrentStep(): void {
  document.getElementById(CURRENT_STEP_ELEMENT_ID)?.scrollIntoView({ block: "start", behavior: "smooth" });
}
