// Spec: content.md D-17 and `edit_operations.py`: `based_on` is the version the editor read, so nobody overwrites a
// change they did not see. So a form's save names the version it was opened on, or the one it last saved itself. The
// edits, the save and what a form remembers are the real ones; the server is a double that applies D-17's one rule
// (`item_edits.py`, tested in the server's own tests).
import { beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../../api/apiSchema";
import type { ItemEdit } from "../../../api/content/changeSetsApi";
import { OwnSaves, type CommitBuilder } from "../../changeSets";
import { COMMIT_ONLY } from "./changeSetStep";
import { itemEditAt, replacingTargetOf, type ItemTarget } from "./itemEdits";

const server = vi.hoisted(() => {
  const trees = new Map<string, ReadonlyMap<string, string>>();
  const heads = new Map<string, string>();
  const state = { loseAnswer: false, count: 0 };
  /** The head the edits leave on `head`, each item with a new version; refused where one names another than is held. */
  const commit = (changeSetId: string, head: string, edits: readonly ItemEdit[]): string => {
    const tree = new Map(trees.get(head));
    state.count += 1;
    for (const edit of edits) {
      const { item_id: itemId, ...rest } = edit.operation === "carry" ? edit.edit : edit;
      const named = "based_on" in rest ? (rest.based_on ?? null) : null;
      if (named !== null && named !== tree.get(itemId ?? ""))
        throw new Error(`conflict: held ${tree.get(itemId ?? "")}`);
      tree.set(itemId ?? "", `v${String(state.count)}`);
    }
    const left = `head-${String(state.count)}`;
    trees.set(left, tree);
    heads.set(changeSetId, left);
    if (state.loseAnswer) throw new TypeError("Failed to fetch");
    return left;
  };
  return { trees, heads, state, commit };
});
vi.mock("../../../api/content/changeSetsApi", () => ({
  proposeItemEdits: (_project: string, title: string, edits: readonly ItemEdit[]) =>
    Promise.resolve().then(() => ({
      kind: "proposed",
      changeSetId: title,
      head: server.commit(title, "main", edits),
    })),
  commitItemEdits: (changeSetId: string, head: string, edits: readonly ItemEdit[]) =>
    Promise.resolve().then(() => server.commit(changeSetId, head, edits)),
  readChangeSetHead: (changeSetId: string) => Promise.resolve(server.heads.get(changeSetId)),
  itemReferenceAt: (_project: string, commit: string | null, itemId: string) => {
    const version = server.trees.get(commit ?? "main")?.get(itemId);
    return Promise.resolve(version === undefined ? null : `${itemId}@${version}`);
  },
}));
vi.mock("../../../api/content/itemsApi", () => ({
  readItemShowing: (reference: string) =>
    Promise.resolve({ ownProjectId: reference.startsWith("library") ? "library" : "project" }),
}));

const CONTENT = { kind: "prompt", name: "Fictional", text: "Ask." } as unknown as ApiSchema<"ItemContent">;
const NEW = { kind: "new", title: "A" } as const;
const INTO_A = { kind: "existing", changeSetId: "A" } as const;
const itemOnMain = () => replacingTargetOf({ itemId: "item", reference: "item@v0" });

/** A form of `target`: each call saves its draft once more, by `commits` commits. */
function form(target: ItemTarget, commits = 1) {
  const own = new OwnSaves();
  const build: CommitBuilder = async (head) => [await itemEditAt("project", head, target, CONTENT)];
  return (choice: Parameters<typeof COMMIT_ONLY.save>[1]) =>
    COMMIT_ONLY.save("project", choice, Array<CommitBuilder>(commits).fill(build), own);
}
const heldInA = (itemId: string) => server.trees.get(server.heads.get("A") ?? "")?.get(itemId);

beforeEach(() => {
  server.trees.clear();
  server.heads.clear();
  Object.assign(server.state, { loseAnswer: false, count: 0 });
  server.trees.set("main", new Map([["item", "v0"]]));
});

it("saves again from the same form, on what it saved before", async () => {
  const save = form(itemOnMain());
  await save(NEW);
  await save(INTO_A);
  await save(INTO_A);
  expect(heldInA("item")).toBe("v3");
});

it("refuses a second form opened on the current version, and leaves the first edit as it was", async () => {
  await form(itemOnMain())(NEW);
  await expect(form(itemOnMain())(INTO_A)).rejects.toThrow("conflict: held v1");
  expect(heldInA("item")).toBe("v1");
  // The way on: a form opened on the change set's version saves.
  await form(replacingTargetOf({ itemId: "item", reference: "item@v1" }))(INTO_A);
  expect(heldInA("item")).toBe("v3");
});

it("refuses the first form's next save once another changed the item there", async () => {
  const save = form(itemOnMain());
  await save(NEW);
  await form(replacingTargetOf({ itemId: "item", reference: "item@v1" }))(INTO_A);
  await expect(save(INTO_A)).rejects.toThrow("conflict: held v2");
});

it("saves in two commits, as a Workflow's retirement does", async () => {
  await form(itemOnMain(), 2)(NEW);
  expect(heldInA("item")).toBe("v2");
});

it("proposes a draft saved in one change set in a new one too, on the version the project holds", async () => {
  const save = form(itemOnMain());
  await save(NEW);
  await expect(save(NEW)).resolves.toMatchObject({ kind: "committed" });
});

it("changes its own copy of a library's item when saved again, and refuses once another changed the copy", async () => {
  const target = replacingTargetOf({ itemId: "library-item", reference: "library-item@l0" });
  const copy = target.base === null ? "" : (target.copyAs ?? "");
  const save = form(target);
  await save(NEW);
  await save(INTO_A);
  expect(heldInA(copy)).toBe("v2");
  await form(replacingTargetOf({ itemId: copy, reference: `${copy}@v2` }))(INTO_A);
  await expect(save(INTO_A)).rejects.toThrow("conflict: held v3");
});

it("saves its new item again on what it saved, also in a later change set, and undoes no other's", async () => {
  const save = form({ itemId: "made", base: null });
  await save(NEW);
  await save(INTO_A);
  expect(heldInA("made")).toBe("v2");
  // Merged, and a change set opened on it: the form goes on from its own version.
  const merged = server.heads.get("A") ?? "";
  server.heads.set("B", merged);
  await save({ kind: "existing", changeSetId: "B" });
  // Another changed it since: refused, there and where the form saved first.
  for (const changeSetId of ["A", "C"]) {
    server.heads.set(changeSetId, merged);
    server.commit(changeSetId, merged, [{ ...replace(null), item_id: "made" } as ItemEdit]);
    await expect(save({ kind: "existing", changeSetId })).rejects.toThrow("conflict: held");
  }
});

it("refuses, and loses nothing, where the answer to its own save into an open change set was lost", async () => {
  server.trees.set("head-a", new Map([["item", "v0"]]));
  server.heads.set("A", "head-a");
  const save = form(itemOnMain());
  server.state.loseAnswer = true;
  await expect(save(INTO_A)).rejects.toThrow("Failed to fetch");
  server.state.loseAnswer = false;
  await expect(save(INTO_A)).rejects.toThrow("conflict: held v1");
  expect(heldInA("item")).toBe("v1");
});

const replace = (basedOn: string | null): ItemEdit => ({
  operation: "replace",
  item_id: "item",
  content: CONTENT,
  based_on: basedOn,
});
const carry = (basedOn: string): ItemEdit =>
  ({ operation: "carry", edit: replace(basedOn), copies: [] }) as unknown as ItemEdit;
it.each<[string, ItemEdit | null, ItemEdit, string | null]>([
  ["no earlier save", null, replace("v0"), "v0"],
  ["an earlier save, from the same version", replace("v0"), replace("v0"), "v1"],
  ["an earlier save, and the change set read again since", replace("v0"), replace("v5"), "v5"],
  ["a Workflow's edit with the copies it carries", carry("v0"), carry("v0"), "v1"],
])("names the right version after %s", async (_what, before, edit, named) => {
  const own = new OwnSaves();
  server.trees.set("head-own", new Map([["item", "v1"]]));
  if (before !== null) own.remember("A", [before], "head-own");
  const [built] = await own.onOwn("project", "A", [edit]);
  const inner = built?.operation === "carry" ? built.edit : built;
  expect(inner).toMatchObject({ based_on: named });
  expect(built?.operation).toBe(edit.operation);
});
