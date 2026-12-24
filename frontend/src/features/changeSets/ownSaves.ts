import { itemReferenceAt, type ItemEdit } from "../../api/content/changeSetsApi";
import { parseDocumentVersionRef } from "../../shared/references/contentReferences";

type Replacement = Extract<ItemEdit, { operation: "replace" }>;

/**
 * What one form's own saves left in each change set: by item, the version its edit named and the head its commit made.
 * An edit names the version its form read (content.md D-17), so the server refuses it where the change set holds
 * another. A form that saves again has not read what it saved before, it wrote it: such an edit names that version. It
 * lives as long as the form; another form of the same item, in this tab or not, has its own.
 */
export class OwnSaves {
  readonly #last = new Map<string, { readonly named: string | null; readonly head: string }>();

  /** The edits a commit left at `head`, as they were built. */
  remember(changeSetId: string, edits: readonly ItemEdit[], head: string): void {
    for (const edit of edits) {
      const { item_id: itemId, ...rest } = edit.operation === "carry" ? edit.edit : edit;
      const named = "based_on" in rest ? (rest.based_on ?? null) : null;
      if (itemId === undefined || itemId === null) continue;
      this.#last.set(`${changeSetId} ${itemId}`, { named, head });
      this.#last.set(itemId, { named, head });
    }
  }

  /** `edits` for the change set, each replacement of an item this form saved there naming the version it saved. */
  onOwn(projectId: string, changeSetId: string, edits: readonly ItemEdit[]): Promise<ItemEdit[]> {
    return Promise.all(
      edits.map(async (edit) => {
        const replacement = replacementOf(edit);
        const last = replacement === null ? undefined : this.#lastSave(changeSetId, replacement);
        // A form that read the change set again names what it read there, not what it once saved.
        if (replacement === null || last === undefined || (replacement.based_on ?? null) !== last.named) return edit;
        const saved = await itemReferenceAt(projectId, last.head, replacement.item_id);
        const own = {
          ...replacement,
          based_on: saved === null ? null : (parseDocumentVersionRef(saved)?.version ?? null),
        };
        return edit.operation === "carry" ? { ...edit, edit: own } : own;
      }),
    );
  }

  /** In this change set; of an item the form made itself, whose edits name no version, else the last one anywhere. */
  #lastSave(changeSetId: string, { item_id: itemId, based_on: named = null }: Replacement) {
    return this.#last.get(`${changeSetId} ${itemId}`) ?? (named === null ? this.#last.get(itemId) : undefined);
  }
}

/** The replacement an edit makes, by itself or with the copies a Workflow's edit carries. */
function replacementOf(edit: ItemEdit): Replacement | null {
  const inner = edit.operation === "carry" ? edit.edit : edit;
  return inner.operation === "replace" ? inner : null;
}
