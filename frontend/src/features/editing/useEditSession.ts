import { useCallback, useEffect, useRef, useState } from "react";
import { useSubmission, type SubmissionState } from "../../shared/state/useSubmission";
import { useUnsavedDraft } from "../processAuthoring/draft/useUnsavedDraft";
import { stagedEdit, withoutStaged, withStaged, type StagedEdits } from "./stagedEdits";

export interface EditSession<Edit> {
  /** The edits made in place and not yet saved, in the order they were made. */
  readonly edits: StagedEdits<Edit>;
  readonly editOf: (key: string) => Edit | undefined;
  readonly stage: (key: string, edit: Edit) => void;
  readonly unstage: (key: string) => void;
  /** Drop every unsaved edit. */
  readonly discard: () => void;
  /** Save every edit through the owner's write; they leave the session once it succeeded. */
  readonly save: () => void;
  readonly saving: SubmissionState;
}

/**
 * Edit in place, then one explicit Save or Discard (F96, as v1's annotation review held its
 * edits until Accept). The session only holds the edits: `write` is the owner's own write
 * path, such as a term's change set proposal, so nothing writes beside it. While edits wait,
 * leaving the page asks first (`UnsavedDraftGuard`), and its "Save" saves them.
 */
export function useEditSession<Edit>(write: (edits: readonly Edit[]) => Promise<void>): EditSession<Edit> {
  const [edits, setEdits] = useState<StagedEdits<Edit>>([]);
  const { state: saving, submit, reset } = useSubmission();
  const { connectSaver } = useUnsavedDraft(edits);
  // The draft guard's Save and a save's write read the edits and write of the last render.
  const latest = useRef({ edits, write });
  useEffect(() => {
    latest.current = { edits, write };
  });

  /** Write `saved`; edits made meanwhile stay for the next save. */
  const writeEdits = useCallback(async (saved: StagedEdits<Edit>) => {
    await latest.current.write(saved.map((staged) => staged.edit));
    setEdits((now) => now.filter((staged) => !saved.includes(staged)));
  }, []);

  useEffect(() => {
    connectSaver({ save: () => writeEdits(latest.current.edits).then(() => true, () => false) });
    return () => { connectSaver(null); };
  }, [connectSaver, writeEdits]);

  const changed = (next: (current: StagedEdits<Edit>) => StagedEdits<Edit>) => {
    if (saving.status === "failed") reset();
    setEdits(next);
  };
  return {
    edits,
    editOf: (key) => stagedEdit(edits, key),
    stage: (key, edit) => { changed((current) => withStaged(current, key, edit)); },
    unstage: (key) => { changed((current) => withoutStaged(current, key)); },
    discard: () => { changed(() => []); },
    save: () => { if (edits.length > 0) submit(() => writeEdits(edits)); },
    saving,
  };
}
