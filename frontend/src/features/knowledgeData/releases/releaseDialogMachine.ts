import type { Publication, ReleaseSummary } from "../../../api/knowledgeData/releaseDecoders";
import type { UiError } from "../../../errors/uiError";
import { defineStateMachine, IllegalStateTransitionError } from "../../../shared/state/stateMachine";

/**
 * The release dialog's steps and states (knowledge-data.md K-12): what, metadata, where;
 * then the release is made and, if chosen, published to ResearchSpace. Pure, so every
 * transition is tested without a screen.
 */

export const RELEASE_STEPS = ["what", "metadata", "where"] as const;
export type ReleaseStep = (typeof RELEASE_STEPS)[number];

export interface ReleaseDraft {
  /** The chosen model version's commit. */
  readonly modelVersion: string | null;
  /** Accepted results whose inclusion differs from their default. */
  readonly overrides: ReadonlyMap<string, boolean>;
  readonly title: string;
  readonly licence: string;
  readonly description: string;
  readonly toResearchSpace: boolean;
}

export type ReleaseDialogState =
  | { readonly status: "editing"; readonly step: ReleaseStep; readonly error: UiError | null }
  | { readonly status: "releasing" }
  | { readonly status: "publishing"; readonly release: ReleaseSummary }
  | { readonly status: "done"; readonly release: ReleaseSummary; readonly publication: Publication | null; readonly publishError: UiError | null };

export type ReleaseDialogEvent =
  | { readonly type: "go"; readonly step: ReleaseStep }
  | { readonly type: "submit" }
  | { readonly type: "refused"; readonly error: UiError }
  | { readonly type: "released"; readonly release: ReleaseSummary; readonly publish: boolean }
  | { readonly type: "published"; readonly publication: Publication }
  | { readonly type: "publishFailed"; readonly error: UiError };

export const INITIAL_RELEASE_DIALOG: ReleaseDialogState = { status: "editing", step: "what", error: null };

/** An illegal event (such as "submit" before the last step) is a defect and throws. */
export const releaseDialogTransition = defineStateMachine<ReleaseDialogState, ReleaseDialogEvent>("release dialog", {
  editing: {
    go: (_state, event) => ({ status: "editing", step: event.step, error: null }),
    submit: (state) => {
      if (state.step !== "where") throw new IllegalStateTransitionError("release dialog", `editing ${state.step}`, "submit");
      return { status: "releasing" };
    },
  },
  releasing: {
    // A refused release changes nothing; its report belongs to what was picked.
    refused: (_state, event) => ({ status: "editing", step: "what", error: event.error }),
    released: (_state, event) =>
      event.publish
        ? { status: "publishing", release: event.release }
        : { status: "done", release: event.release, publication: null, publishError: null },
  },
  publishing: {
    published: (state, event) => ({ status: "done", release: state.release, publication: event.publication, publishError: null }),
    publishFailed: (state, event) => ({ status: "done", release: state.release, publication: null, publishError: event.error }),
  },
  done: {},
});

/** Whether a step's own fields are complete, so the dialog may move past it. */
export function stepComplete(step: ReleaseStep, draft: ReleaseDraft, members: readonly string[]): boolean {
  switch (step) {
    case "what":
      return draft.modelVersion !== null && members.length > 0;
    case "metadata":
      return draft.title.trim() !== "" && draft.licence.trim() !== "";
    case "where":
      return true;
  }
}

/** The first step that is not complete yet, or `null` when every step is. */
export function firstIncompleteStep(draft: ReleaseDraft, members: readonly string[]): ReleaseStep | null {
  return RELEASE_STEPS.find((step) => !stepComplete(step, draft, members)) ?? null;
}
