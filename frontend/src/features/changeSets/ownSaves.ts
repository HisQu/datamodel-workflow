import { itemReferenceAt, type ItemEdit } from "../../api/content/changeSetsApi";
import { UiErrorException } from "../../errors/uiError";
import { parseDocumentVersionRef } from "../../shared/references/contentReferences";

/**
 * What one form's own saves wrote. An edit names the version its form read (content.md D-17), so the server refuses it
 * where the change set or `main` holds another. A form that saves again has not read what it saved before, it wrote it:
 * where exactly that version is held, the edit names it. It lives as long as the form; another form of the same item,
 * in this tab or not, has its own.
 */
export class OwnSaves {
  /** By item, the head the form's last save of it left in each change set. */
  readonly #heads = new Map<string, ReadonlyMap<string, string>>();
  /** Where the last save went, so its refusal leads there: the open change set, or `null` for a new one. */
  into: string | null = null;
  /** The edits the last save sent last, for a proposal whose answer was lost. */
  sent: readonly ItemEdit[] | null = null;

  /** The edits a write left at `writtenHead`, as its answer says; without one, none counts as the form's own. */
  remember(changeSetId: string, edits: readonly ItemEdit[], writtenHead: string | null): void {
    for (const { item_id: itemId } of edits.map(innerEdit)) {
      if (writtenHead === null || itemId === undefined || itemId === null) continue;
      this.#heads.set(itemId, new Map(this.#heads.get(itemId)).set(changeSetId, writtenHead));
    }
  }

  /**
   * `edits` for a commit on `head` (`null`: on `main`), each on the version held there if the form wrote exactly that
   * one. Of an item the form made itself, a copy it derived too, it has no other version to name, and the server
   * compares nothing without one: the form refuses for it (PRV-189).
   */
  onOwn(projectId: string, head: string | null, edits: readonly ItemEdit[]): Promise<ItemEdit[]> {
    return Promise.all(
      edits.map(async (edit) => {
        const inner = innerEdit(edit);
        const continues = inner.operation === "derive" && inner.intent === "continue";
        if ((inner.operation !== "replace" && !continues) || !inner.item_id) return edit;
        const itemId = inner.item_id;
        const unnamed = continues || (inner.operation === "replace" && !inner.based_on);
        const own = [...(this.#heads.get(itemId)?.values() ?? [])];
        const held = own.length > 0 || unnamed ? await itemReferenceAt(projectId, head, itemId) : null;
        if (held === null) return edit;
        const wrote = await Promise.all(own.map((left) => itemReferenceAt(projectId, left, itemId)));
        if (!wrote.includes(held)) {
          if (unnamed) throw heldByAnother(itemId, held);
          return edit;
        }
        if (inner.operation !== "replace") return edit;
        const named = { ...inner, based_on: parseDocumentVersionRef(held)?.version ?? null };
        return edit.operation === "carry" ? { ...edit, edit: named } : named;
      }),
    );
  }
}

/** The edit itself, without the copies a Workflow's edit carries. */
const innerEdit = (edit: ItemEdit) => (edit.operation === "carry" ? edit.edit : edit);

/** The server's own refusal of an edit based on another version than the one held (`item_edits.py`). */
const heldByAnother = (itemId: string, held: string) =>
  new UiErrorException({
    kind: "problem",
    problem: {
      type: "urn:dmw:error:content_version_conflict",
      title: "",
      status: 409,
      detail: "The item is held in a version this form neither read nor saved.",
      instance: "",
      code: "content_version_conflict",
      requestId: "",
      details: { item_id: itemId, current_version: held },
    },
  });
