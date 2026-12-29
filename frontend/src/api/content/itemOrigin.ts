import { readArray, readObject, readString } from "../http/jsonDecoding";

/** What the server records of an artifact version's making (P-13): the change set that brought it, and its Run. */
export interface ItemMadeBy {
  readonly changeSetId: string;
  readonly thread: string | null;
  /** The Workflow version the Run followed; `null` where it followed none or none is given. */
  readonly workflow: string | null;
  /** `<thread id>#<entry number>` each. */
  readonly originEntries: readonly string[];
}

/** `null` if no merge from a Thread brought the version. */
export function decodeMadeBy(value: unknown): ItemMadeBy | null {
  if (value === null || value === undefined) {
    return null;
  }
  const madeBy = readObject(value, "made by");
  const optional = (member: string) => (typeof madeBy[member] === "string" ? madeBy[member] : null);
  return {
    changeSetId: readString(madeBy, "change_set_id"),
    thread: optional("thread"),
    workflow: optional("workflow"),
    originEntries: readArray(madeBy["origin_entries"] ?? [], "origin entries", (entry) =>
      readString({ entry }, "entry"),
    ),
  };
}

/** What made a version: a run of a Workflow; a Run whose Workflow is not known; or, with neither recorded, a hand. */
export type ItemOrigin =
  | {
      readonly kind: "workflow";
      readonly name: string;
      readonly reference: string;
      readonly thread: string | null;
    }
  | { readonly kind: "run"; readonly thread: string }
  | { readonly kind: "hand" };

/** The one place that decides it. `workflowName`: the Workflow's name, where it could be read. */
export function artifactOrigin(
  madeBy: Pick<ItemMadeBy, "workflow" | "thread"> | null,
  workflowName: string | null,
): ItemOrigin {
  const { workflow = null, thread = null } = madeBy ?? {};
  if (workflow !== null) return { kind: "workflow", name: workflowName ?? workflow, reference: workflow, thread };
  return thread === null ? { kind: "hand" } : { kind: "run", thread };
}
