import { commitItemEdits, proposeItemEdits, readChangeSetHead, type ItemEdit } from "../../api/content/changeSetsApi";
import { notifyChangeSetsChanged } from "./changeSetEvents";
import { OwnSaves } from "./ownSaves";

/** Where a proposal goes: a new change set, or one the user already has open. */
export type ChangeSetChoice =
  { readonly kind: "new"; readonly title: string } | { readonly kind: "existing"; readonly changeSetId: string };

/**
 * The edits of one commit, built for the head they apply to: `null` for the first commit
 * of a new change set (it applies to `main`), else the change set's head. A later commit
 * can read what an earlier one wrote at that head, such as the version of a new prompt a
 * step pins (authoring-ui.md AU-3: several drafts in one change set, in a row).
 */
export type CommitBuilder = (head: string | null) => Promise<readonly ItemEdit[]>;

/**
 * Commit each builder's edits in order into the chosen change set. A builder that returns no
 * edits makes no commit. A new change set opens with the first builder's edits that change
 * something; until then each builder builds on `main`. If none does, none opens: nothing to
 * change. A commit tells the lists of change sets, here and in the other pane. `onOpened` hears
 * of the change set a new one opened as soon as it stands, so a caller whose later commit fails
 * can go on in it. `own` keeps what the form saved and where, so that its next save builds on that.
 */
export async function commitToChangeSet(
  projectId: string,
  choice: ChangeSetChoice,
  builders: readonly CommitBuilder[],
  retryKey?: string,
  onOpened?: (changeSetId: string) => void,
  own: OwnSaves = new OwnSaves(),
): Promise<{ readonly kind: "proposed"; readonly changeSetId: string } | { readonly kind: "nothingToChange" }> {
  let changeSetId: string | null = choice.kind === "existing" ? choice.changeSetId : null;
  own.sent = null;
  for (const build of builders) {
    own.into = changeSetId;
    if (changeSetId === null && choice.kind === "new") {
      const edits = await own.onOwn(projectId, null, await build(null));
      own.sent = edits;
      const proposed = edits.length === 0 ? null : await proposeItemEdits(projectId, choice.title, edits, retryKey);
      if (proposed?.kind !== "proposed") continue;
      changeSetId = proposed.changeSetId;
      own.into = changeSetId;
      own.remember(changeSetId, edits, proposed.writtenHead);
      onOpened?.(changeSetId);
      if (proposed.writtenHead !== null) continue;
      // An earlier proposal of this step, such as another tab's, opened it: these edits are not in it yet.
    }
    if (changeSetId === null) {
      throw new Error("A change set to commit to is missing.");
    }
    const head = await readChangeSetHead(changeSetId);
    const edits = await own.onOwn(projectId, head, await build(head));
    if (edits.length > 0) own.remember(changeSetId, edits, await commitItemEdits(changeSetId, head, edits));
  }
  if (changeSetId === null) return { kind: "nothingToChange" };
  notifyChangeSetsChanged();
  return { kind: "proposed", changeSetId };
}
