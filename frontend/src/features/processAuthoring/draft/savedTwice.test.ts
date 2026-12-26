// Spec: content.md D-17 and `edit_operations.py`: `based_on` is the version the editor read, so nobody overwrites a
// change they did not see. So a form's save names the version it was opened on, or the one it last saved itself. The
// edits, the save and what a form remembers are the real ones; the server is a double that applies D-17's one rule and
// takes a created item once (`item_edits.py`), and says the head each write left (tested in the server's own tests).
import { beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../../api/apiSchema";
import type { ItemEdit } from "../../../api/content/changeSetsApi";
import { toUiError } from "../../../errors/uiError";
import { OwnSaves, type CommitBuilder } from "../../changeSets";
import { answeringStep, COMMIT_ONLY } from "./changeSetStep";
import { derivingTargetOf, itemEditAt, replacingTargetOf, type ItemTarget } from "./itemEdits";

const server = vi.hoisted(() => {
  const trees = new Map<string, ReadonlyMap<string, string>>();
  const heads = new Map<string, string>();
  const state = { loseAnswer: false, meanwhile: "", count: 0 };
  /** The head the edits leave on `head`, each item with a new version; refused where one names another than is held. */
  const commit = (changeSetId: string, head: string, edits: readonly ItemEdit[]): string => {
    const tree = new Map(trees.get(head));
    state.count += 1;
    for (const edit of edits) {
      const { item_id: itemId, ...rest } = edit.operation === "carry" ? edit.edit : edit;
      const named = "based_on" in rest ? (rest.based_on ?? null) : null;
      if (named !== null && named !== tree.get(itemId ?? ""))
        throw new Error(`conflict: held ${tree.get(itemId ?? "")}`);
      if (rest.operation === "create" && tree.has(itemId ?? "")) throw new Error("A created item needs a new item ID.");
      tree.set(itemId ?? "", `v${String(state.count)}`);
    }
    const left = `head-${String(state.count)}`;
    trees.set(left, tree);
    heads.set(changeSetId, left);
    if (state.loseAnswer) throw new TypeError("Failed to fetch");
    const itemId = state.meanwhile;
    state.meanwhile = "";
    if (itemId !== "") commit(changeSetId, left, [{ operation: "replace", item_id: itemId } as unknown as ItemEdit]);
    return left;
  };
  return { trees, heads, state, commit };
});
vi.mock("../../../api/content/changeSetsApi", () => ({
  proposeItemEdits: (_project: string, title: string, edits: readonly ItemEdit[], key?: string) =>
    Promise.resolve().then(() => ({
      kind: "proposed",
      changeSetId: title,
      // Under its key again, a proposal finds the change set and writes nothing (`_resume_proposal`).
      writtenHead: key !== undefined && server.heads.has(title) ? null : server.commit(title, "main", edits),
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

/** A form of `target`: each call saves its draft once more. */
function form(target: ItemTarget, step = COMMIT_ONLY, own = new OwnSaves()) {
  const build: CommitBuilder = async (head) => [await itemEditAt("project", head, target, CONTENT)];
  return (choice: Parameters<typeof COMMIT_ONLY.save>[1]) => step.save("project", choice, [build], own);
}
const by = (itemId: string) =>
  ({ operation: "replace", item_id: itemId, content: CONTENT, based_on: null }) as ItemEdit;
const another = (changeSetId: string, itemId: string) =>
  server.commit(changeSetId, server.heads.get(changeSetId) ?? "", [by(itemId)]);
const heldInA = (itemId: string) => server.trees.get(server.heads.get("A") ?? "")?.get(itemId);

beforeEach(() => {
  server.trees.clear();
  server.heads.clear();
  Object.assign(server.state, { loseAnswer: false, meanwhile: "", count: 0 });
  server.trees.set("main", new Map([["item", "v0"]]));
});

it("refuses a second form opened on the current version, and leaves the first edit as it was", async () => {
  await form(itemOnMain())(NEW);
  await expect(form(itemOnMain())(INTO_A)).rejects.toThrow("conflict: held v1");
  expect(heldInA("item")).toBe("v1");
  // The way on: a form opened on the change set's version saves.
  await form(replacingTargetOf({ itemId: "item", reference: "item@v1" }))(INTO_A);
  expect(heldInA("item")).toBe("v3");
});

it("refuses a second tab of one waiting step, each time it saves, and leaves the first tab's edit", async () => {
  const step = () => answeringStep(vi.fn(), null, () => Promise.resolve({ threadId: "run", entry: 1 }));
  await form(itemOnMain(), step())(NEW);
  const second = form(itemOnMain(), step());
  for (let time = 0; time < 2; time += 1) await expect(second(NEW)).rejects.toThrow("conflict: held v1");
  expect(heldInA("item")).toBe("v1");
});

it("says where a save went: to the change set its step opened before, whatever is chosen since", async () => {
  const own = new OwnSaves();
  const answer = vi.fn().mockRejectedValue(new Error("no Run answers"));
  const before = vi.fn().mockResolvedValue({ threadId: "run", entry: 1 });
  const save = form(itemOnMain(), answeringStep(answer, null, before), own);
  server.state.loseAnswer = true;
  await expect(save(NEW)).rejects.toThrow("Failed to fetch");
  expect(own.into).toBeNull();
  server.state.loseAnswer = false;
  await expect(save({ kind: "existing", changeSetId: "B" })).rejects.toThrow("conflict: held v1");
  expect(own.into).toBe("A");
  // Opened, and its step not answered: it stands there. One that fails before it is sent went nowhere.
  const other = form({ itemId: "made", base: null }, answeringStep(answer, null, before), own);
  await expect(other({ kind: "new", title: "C" })).rejects.toThrow("no Run answers");
  expect(own.into).toBe("C");
  before.mockRejectedValue(new Error("no Run starts"));
  await expect(form(itemOnMain(), answeringStep(answer, null, before), own)(NEW)).rejects.toThrow("no Run starts");
  expect(own.into).toBeNull();
});

it("goes on, outside a step, in the change set its first commit opened, where its second failed", async () => {
  const own = new OwnSaves();
  const build =
    (edit: ItemEdit): CommitBuilder =>
    () =>
      Promise.resolve([edit]);
  const commits = [build(by("made")), build({ ...by("item"), based_on: "stale" } as ItemEdit)];
  await expect(COMMIT_ONLY.save("project", NEW, commits, own)).rejects.toThrow("conflict: held v0");
  // What the form chooses for its next save (`AddToChangeSet`).
  expect(own.into).toBe("A");
});

const COPIED = replacingTargetOf({ itemId: "library-item", reference: "library-item@l0" });
const DERIVED = derivingTargetOf({ itemId: "library-step", reference: "library-step@s0" }, null);
it.each<[string, ItemTarget, string]>([
  ["the project's own item", itemOnMain(), "item"],
  ["its copy of a library's item", COPIED, (COPIED.base === null ? null : COPIED.copyAs) ?? ""],
  ["its new item", { itemId: "made", base: null }, "made"],
  ["a step it derived", DERIVED, (DERIVED.base === null ? null : DERIVED.derivation?.itemId) ?? ""],
])("saves %s again on what it wrote, also once merged, and undoes no other's change", async (_what, target, itemId) => {
  const save = form(target);
  await save(NEW);
  await save(INTO_A);
  expect(heldInA(itemId)).toBe("v2");
  // Into a new change set before that is merged: on what `main` holds.
  await save({ kind: "new", title: "B" });
  // Merged: the next proposal goes on from the version it wrote, which `main` holds now.
  server.trees.set("main", server.trees.get(server.heads.get("A") ?? "") ?? new Map());
  await save(NEW);
  expect(heldInA(itemId)).toBe("v4");
  // Another changed it since, in the change set and on `main`: refused in both.
  another("A", itemId);
  server.trees.set("main", server.trees.get(server.heads.get("A") ?? "") ?? new Map());
  for (const choice of [INTO_A, NEW]) await expect(save(choice)).rejects.toThrow("conflict: held v5");
  expect(heldInA(itemId)).toBe("v5");
});

it.each([NEW, INTO_A])("takes no change made before its save was answered for its own: %o", async (choice) => {
  if (choice === INTO_A) await form({ itemId: "other", base: null })(NEW);
  const save = form(itemOnMain());
  server.state.meanwhile = "item";
  await save(choice);
  await expect(save(INTO_A)).rejects.toThrow("conflict: held");
});

it.each<[string, ItemTarget, boolean]>([
  ["item", itemOnMain(), false],
  ["made", { itemId: "made", base: null }, false],
  ["made", { itemId: "made", base: null }, true],
])("refuses %s where the answer to its save was lost, and names the version held", async (itemId, target, changed) => {
  await form({ itemId: "other", base: null })(NEW);
  const save = form(target);
  server.state.loseAnswer = true;
  await expect(save(INTO_A)).rejects.toThrow("Failed to fetch");
  server.state.loseAnswer = false;
  if (changed) another("A", itemId);
  const held = heldInA(itemId) ?? "";
  const refused = await save(INTO_A).catch((caught: unknown) => JSON.stringify([toUiError(caught), String(caught)]));
  expect(refused).toMatch(new RegExp(`conflict.*${held}`));
  expect(heldInA(itemId)).toBe(held);
});

it("names the version it wrote in a Workflow's edit with the copies it carries", async () => {
  const own = new OwnSaves();
  const carry = (basedOn: string) => ({ operation: "carry", edit: { ...by("item"), based_on: basedOn }, copies: [] });
  server.trees.set("head-own", new Map([["item", "v1"]]));
  own.remember("A", [carry("v0") as unknown as ItemEdit], "head-own");
  const [built] = await own.onOwn("project", "head-own", [carry("v0") as unknown as ItemEdit]);
  expect(built).toEqual(carry("v1"));
});
