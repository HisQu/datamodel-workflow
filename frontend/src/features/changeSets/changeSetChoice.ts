import { commitItemEdits, proposeItemEdits, readChangeSetHead, type ItemEdit } from "../../api/content/changeSetsApi";

/** Where a proposal goes: a new change set, or one the user already has open. */
export type ChangeSetChoice =
  | { readonly kind: "new"; readonly title: string }
  | { readonly kind: "existing"; readonly changeSetId: string };

/**
 * The edits of one commit, built for the head they apply to: `null` for the first commit
 * of a new change set (it applies to `main`), else the change set's head. A later commit
 * can read what an earlier one wrote at that head, such as the version of a new prompt a
 * step pins (authoring-ui.md AU-3: several drafts in one change set, in a row).
 */
export type CommitBuilder = (head: string | null) => Promise<readonly ItemEdit[]>;

/**
 * Commit each builder's edits in order into the chosen change set; returns its ID. A
 * builder that returns no edits makes no commit. A new change set opens with the first
 * builder's edits, even none.
 */
export async function commitToChangeSet(projectId: string, choice: ChangeSetChoice, builders: readonly CommitBuilder[]): Promise<string> {
  let changeSetId: string | null = choice.kind === "existing" ? choice.changeSetId : null;
  for (const build of builders) {
    if (changeSetId === null && choice.kind === "new") {
      changeSetId = await proposeItemEdits(projectId, choice.title, await build(null));
      continue;
    }
    if (changeSetId === null) {
      throw new Error("A change set to commit to is missing.");
    }
    const head = await readChangeSetHead(changeSetId);
    const edits = await build(head);
    if (edits.length > 0) {
      await commitItemEdits(changeSetId, head, edits);
    }
  }
  if (changeSetId === null) {
    throw new Error("Nothing was committed.");
  }
  return changeSetId;
}
