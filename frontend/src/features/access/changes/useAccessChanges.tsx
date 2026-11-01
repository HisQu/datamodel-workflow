import { useCallback, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import UndoNotice from "../../../ui/feedback/UndoNotice";
import ReasonDialog from "./ReasonDialog";

/**
 * One change of who may do what: a group's set, a member, an inclusion or the order. Grants
 * apply at once, with Undo (redesign R3-2 "Saving", PV3-1); Undo is the inverse write, made
 * the same way, so it asks for a reason too when it switches the server's keys on again.
 */
export interface AccessChange {
  /** Says what changed, once it has: "Contributors can now make releases." */
  readonly done: string;
  /** Set when the change switches on the server's keys: the reason dialog's title. */
  readonly reasonTitle: string | null;
  readonly apply: (reason: string | null) => Promise<void>;
  /** Reverses it; `null` where nothing does, or for an undo itself. */
  readonly inverse: AccessChange | null;
}

export interface AccessChanges {
  readonly run: (change: AccessChange) => void;
  readonly busy: boolean;
  /** The reason dialog, the Undo notice and a refusal: render once on the screen. */
  readonly feedback: ReactNode;
}

/** Runs changes one at a time; `onChanged` reads the list again after each. */
export function useAccessChanges(onChanged: () => void): AccessChanges {
  const { t } = useTranslation();
  const { state, submit, reset } = useSubmission();
  const [asking, setAsking] = useState<AccessChange | null>(null);
  const [undoable, setUndoable] = useState<AccessChange | null>(null);

  const applied = useCallback((change: AccessChange) => {
    onChanged();
    setUndoable(change.inverse === null ? null : change);
  }, [onChanged]);

  const failed = state.status === "failed";
  const run = useCallback((change: AccessChange) => {
    setUndoable(null);
    if (change.reasonTitle !== null) {
      // The dialog shows its own failure; an earlier one beside the list no longer applies.
      if (failed) reset();
      setAsking(change);
      return;
    }
    submit(async () => {
      try {
        await change.apply(null);
      } catch (refusal) {
        // A refusal can mean the list changed meanwhile (a new order, a member gone): show it as it is now.
        onChanged();
        throw refusal;
      }
      applied(change);
    });
  }, [applied, failed, onChanged, reset, submit]);

  const dismiss = useCallback(() => { setUndoable(null); }, []);
  const runInverse = (inverse: AccessChange) => () => { run(inverse); };

  const feedback = (
    <>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
      {asking === null || asking.reasonTitle === null ? null : (
        <ReasonDialog
          title={asking.reasonTitle}
          onConfirm={async (reason) => { await asking.apply(reason); applied(asking); }}
          onClose={() => { setAsking(null); }}
        />
      )}
      {undoable === null || undoable.inverse === null ? null : (
        <UndoNotice message={undoable.done} undoLabel={t("access.undo")} onDismiss={dismiss} onUndo={runInverse(undoable.inverse)} />
      )}
    </>
  );
  return { run, busy: state.status === "submitting", feedback };
}
