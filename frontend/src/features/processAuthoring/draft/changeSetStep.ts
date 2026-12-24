import { createContext } from "react";
import { proposeItemEdits, type ItemEdit } from "../../../api/content/changeSetsApi";
import { getReview } from "../../../api/content/reviewsApi";
import { toUiError } from "../../../errors/uiError";
import { commitToChangeSet, type ChangeSetChoice, type CommitBuilder } from "../../changeSets/changeSetChoice";
import { OwnSaves } from "../../changeSets";

/**
 * What a save did: nothing to change; the change set an edit step was answered with, or whose
 * review the edit joined, in the Thread that reviews it; or, outside an edit step, only the
 * change set.
 */
export type StepSave =
  | { readonly kind: "nothingToChange" }
  | { readonly kind: "answered"; readonly changeSetId: string; readonly threadId: string }
  | { readonly kind: "committed"; readonly changeSetId: string }
  /** The edit step was answered before, such as from another tab: its Run reviews that save, and nothing was written now. */
  | { readonly kind: "savedBefore"; readonly threadId: string };

/**
 * An editor shown as the "Edit an item" step's view (ADR-0031 D2): saving commits the edits
 * into the chosen change set and answers the step with it, and the step's Thread reviews it.
 * The editors don't know where they are shown: in the Thread the step waits; before it, the
 * first save starts the Thread (WA-11: opening the editor creates nothing).
 */
export interface ChangeSetStep {
  readonly save: (
    projectId: string,
    choice: ChangeSetChoice,
    builders: readonly CommitBuilder[],
    /** What the form saved before, so that it can save again (`OwnSaves`). */
    own?: OwnSaves,
  ) => Promise<StepSave>;
  /** The change set the edit was opened for, chosen until the person chooses another. */
  readonly into?: string;
  /** The Thread whose page shows the step, so its review follows right here; `null` elsewhere. */
  readonly shownIn: string | null;
}

/**
 * The one save of an edit step: commit, then `answer`, which names the Thread that reviews the
 * change set. An open change set chosen for the edit that a Thread already reviews takes the
 * edit into that Thread's review, since a change set has one review subject (ADR-0026 D3):
 * the step then answers nothing. A save whose answer failed made its change set, so the next
 * save commits into it and answers with it, never a second one. `before` runs ahead of the
 * commit, such as starting the step's Thread, so a save that can't be answered commits nothing;
 * it names the step the change set answers, whose key a new change set is proposed under, so a
 * save tried again after its proposal's response was lost finds that change set instead of
 * opening a second one in the same Run (review of E3 round 2). A proposal whose answer was lost
 * is recovered first, as it was sent, whatever draft or destination the save now has: the draft
 * saved now goes into that change set, so a revised draft is never reported saved while the
 * proposal holds the first, and no first proposal stays behind (review of E3 round 3). A step
 * answered before, from another tab, writes nothing. `memory` keeps this across the step's
 * rebuilds, such as a language switch.
 */
export function answeringStep(
  answer: (changeSetId: string) => Promise<string>,
  shownIn: string | null,
  before: () => Promise<AnsweredStep | SavedBefore | null> = () => Promise.resolve(null),
  memory: StepMemory = { unanswered: null, lost: null },
): ChangeSetStep {
  return {
    shownIn,
    save: async (projectId, choice, builders, own = new OwnSaves()) => {
      if (memory.unanswered === null && memory.lost !== null) {
        const { key, title, edits } = memory.lost;
        const recovered = await proposeItemEdits(projectId, title, edits, key);
        memory.lost = null;
        if (recovered.kind === "proposed") {
          memory.unanswered = recovered.changeSetId;
          own.remember(recovered.changeSetId, edits, recovered.head);
        }
      }
      const unanswered = memory.unanswered;
      const target: ChangeSetChoice = unanswered === null ? choice : { kind: "existing", changeSetId: unanswered };
      const reviewedIn =
        unanswered === null && target.kind === "existing"
          ? ((await getReview(target.changeSetId)).reviewSubject?.threadId ?? null)
          : null;
      const started = unanswered === null && (reviewedIn === null || reviewedIn === shownIn) ? await before() : null;
      if (started !== null && "savedBefore" in started) return { kind: "savedBefore", threadId: started.threadId };
      const key = started === null ? undefined : proposalKey(started);
      const sent: { edits: readonly ItemEdit[] | null } = { edits: null };
      const recorded =
        target.kind === "new"
          ? builders.map((build, index): CommitBuilder =>
              index > 0
                ? build
                : async (head) => {
                    const edits = await build(head);
                    sent.edits = edits;
                    return edits;
                  },
            )
          : builders;
      let outcome;
      const opened: { changeSetId: string | null } = { changeSetId: null };
      try {
        const onOpened = (changeSetId: string) => {
          opened.changeSetId = changeSetId;
        };
        outcome = await commitToChangeSet(projectId, target, recorded, key, onOpened, own);
      } catch (caught) {
        // A later commit failed after the first opened the change set: the next save goes on in it, so a revised
        // draft replaces what stands there instead of the first proposal being replayed (Sol on 1c37973bb, P2-2).
        if (opened.changeSetId !== null && builders.length > 1) {
          memory.unanswered = opened.changeSetId;
          throw caught;
        }
        // No answer at all, or the server's own failure: the proposal may stand, so the next save recovers it first.
        const failure = toUiError(caught);
        const unknown = failure.kind !== "problem" || failure.problem.status >= 500;
        if (unknown && key !== undefined && sent.edits !== null && target.kind === "new")
          memory.lost = { key, title: target.title, edits: sent.edits };
        throw caught;
      }
      const changeSetId = outcome.kind === "proposed" ? outcome.changeSetId : unanswered;
      if (changeSetId === null) return { kind: "nothingToChange" };
      if (reviewedIn !== null && reviewedIn !== shownIn) return { kind: "answered", changeSetId, threadId: reviewedIn };
      memory.unanswered = changeSetId;
      const threadId = await answer(changeSetId);
      memory.unanswered = null;
      return { kind: "answered", changeSetId, threadId };
    },
  };
}

/** A step's save state across its rebuilds: a change set its answer still waits for, and a proposal whose answer was lost. */
export interface StepMemory {
  unanswered: string | null;
  lost: { readonly key: string; readonly title: string; readonly edits: readonly ItemEdit[] } | null;
}

/** The edit was saved before: the Run waits on a later step than its edit request. */
export interface SavedBefore {
  readonly savedBefore: true;
  readonly threadId: string;
}

/** The edit step a save answers: its Thread and the entry that asks it. */
export interface AnsweredStep {
  readonly threadId: string;
  readonly entry: number;
}

/** The retry key of the one change set an edit step is answered with. */
export function proposalKey(step: AnsweredStep): string {
  return `edit-step-${step.threadId}-${String(step.entry)}`;
}

/**
 * No edit step: a new item's form (ADR-0031 D3's "by hand" is its own Workflow, not built yet)
 * and a part saved inside a larger edit, such as a step made in the Workflow editor, whose own
 * save answers the step. It commits only.
 */
export const COMMIT_ONLY: ChangeSetStep = {
  shownIn: null,
  save: async (projectId, choice, builders, own) => {
    const outcome = await commitToChangeSet(projectId, choice, builders, undefined, undefined, own);
    return outcome.kind === "proposed" ? { kind: "committed", changeSetId: outcome.changeSetId } : outcome;
  },
};

export const ChangeSetStepContext = createContext<ChangeSetStep>(COMMIT_ONLY);
