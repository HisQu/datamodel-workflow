import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { allows } from "./viewerActions";

/** The step that decides a change set, as module B records it (ADR-0026-D3). */
export interface DecidedAt {
  readonly stepKey: string;
  readonly changeSetId: string;
}

/**
 * Whether the Run's page shows this viewer the change set's review at that step (ADR-0031 D4): it is the step the page
 * shows as waiting for an answer (`stepFocus`), it asks about exactly this change set, and the viewer may answer it.
 * Otherwise the page shows another step, or only what the request holds, so the review belongs at its own address.
 */
export function runShowsReview(run: ThreadOverview, { stepKey, changeSetId }: DecidedAt): boolean {
  const asked = run.projection.open_human_step ?? null;
  const shown = run.projection.current_step ?? null;
  return (
    asked !== null &&
    !asked.workflow_left &&
    asked.step_key === stepKey &&
    shown?.step_key === stepKey &&
    shown.display_state === "input" &&
    asked.change_set_id === changeSetId &&
    allows(run.viewer, "answer_request", String(asked.request_entry))
  );
}
