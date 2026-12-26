import { itemReferenceAt, type ItemEdit } from "../../api/content/changeSetsApi";
import { parseProblemDetails } from "../../api/http/problemDetails";
import { UiErrorException } from "../../errors/uiError";
import { parseDocumentVersionRef } from "../../shared/references/contentReferences";

/**
 * What one form's own saves wrote. An edit names the version its form read (content.md D-17), so the server refuses it
 * where another is held. A form that saves again has not read what it saved before, it wrote it: where exactly that
 * version is held, the edit names it. It lives as long as the form; another form, in this tab or not, has its own.
 */
export class OwnSaves {
  /** By item, the head the form's last save of it left in each change set. */
  readonly #heads = new Map<string, ReadonlyMap<string, string>>();
  /** The change set the last save went to, where its refusal leads; `null` while it has reached none. */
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
   * one. Else an edit names the version it read, or, of an item the form made itself, the one it wrote last, and the
   * server refuses. With neither, the server would compare nothing: the form refuses (PRV-189).
   */
  onOwn(projectId: string, head: string | null, edits: readonly ItemEdit[]): Promise<ItemEdit[]> {
    return Promise.all(
      edits.map(async (edit) => {
        const inner = innerEdit(edit);
        const { operation, item_id: itemId } = inner;
        if ((operation !== "create" && operation !== "replace" && operation !== "derive") || !itemId) return edit;
        const heads = this.#heads.get(itemId) ?? new Map<string, string>();
        const read = operation === "replace" && inner.based_on;
        const isNew = operation === "create" || (operation === "derive" && inner.intent !== "continue");
        if (heads.size === 0 && (isNew || read)) return edit;
        const held = await itemReferenceAt(projectId, head, itemId);
        // Not there yet; but where a derived copy this form saved there is gone, the server refuses.
        if (held === null && isNew && (operation === "create" || !heads.has(this.into ?? ""))) return edit;
        const wrote = await Promise.all([...heads.values()].map((left) => itemReferenceAt(projectId, left, itemId)));
        if (read && !wrote.includes(held)) return edit;
        const own = wrote.includes(held) ? held : (wrote.at(-1) ?? null);
        if (own === null && held !== null) throw heldByAnother(itemId, held);
        const based_on = own === null ? null : (parseDocumentVersionRef(own)?.version ?? null);
        if (inner.operation === "create")
          return { operation: "replace", item_id: itemId, content: inner.content, based_on };
        const named = { ...inner, based_on };
        return edit.operation === "carry" ? { ...edit, edit: named } : named;
      }),
    );
  }
}

/** The edit itself, without the copies a Workflow's edit carries. */
const innerEdit = (edit: ItemEdit) => (edit.operation === "carry" ? edit.edit : edit);

/** The server's own refusal of an edit based on another version than the one held (`item_edits.py`). */
function heldByAnother(itemId: string, held: string): UiErrorException {
  const detail = "The item is held in a version this form neither read nor saved.";
  const details = { item_id: itemId, current_version: held };
  const problem = parseProblemDetails({ code: "content_version_conflict", status: 409, detail, details });
  return new UiErrorException(problem === null ? { kind: "unexpected", cause: detail } : { kind: "problem", problem });
}
