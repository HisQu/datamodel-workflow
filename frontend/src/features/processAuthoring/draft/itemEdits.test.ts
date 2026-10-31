import { beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../../api/apiSchema";
import { derivingTargetOf, itemEditAt, replacingTargetOf, type ItemTarget } from "./itemEdits";

/** The project's items by commit (`null`: the latest on `main`): item ID → its `VersionRef`. */
const held = new Map<string | null, Map<string, string>>();

vi.mock("../../../api/content/changeSetsApi", () => ({
  itemReferenceAt: (_project: string, commit: string | null, itemId: string) => Promise.resolve(held.get(commit)?.get(itemId) ?? null),
  readChangeSetHead: () => Promise.resolve("head"),
}));

const CONTENT = { kind: "prompt", name: "Fictional prompt", description: "Asks a fictional question.", text: "Ask." } as unknown as ApiSchema<"ItemContent">;
const WORKFLOW = { kind: "workflow", name: "Fictional Workflow", description: "Runs a fictional step.", structure: { kind: "sequence" }, steps: [], exports: {}, derived_from: null } as unknown as ApiSchema<"ItemContent">;
const LIBRARY_STEP: ItemTarget = { itemId: "library-step", base: "library-step@aaa", derivation: { itemId: "copy", within: "root@rrr", chosen: false } };
const CHOSEN: ItemTarget = { itemId: "own-workflow", base: "own-workflow@aaa", derivation: { itemId: "copy", within: "run@rrr", chosen: true } };

beforeEach(() => {
  held.clear();
});

it("derives a version the project holds neither in the change set nor on main, within the Workflow it is changed in (ADR-0037 D7)", async () => {
  expect(await itemEditAt("project", "head", LIBRARY_STEP, CONTENT)).toEqual({ operation: "derive", source: "library-step@aaa", content: CONTENT, within: "root@rrr", item_id: "copy" });
  expect(await itemEditAt("project", null, LIBRARY_STEP, CONTENT)).toMatchObject({ operation: "derive" });
});

it("replaces the project's own item where it is, unless the person chose to derive it (F33)", async () => {
  held.set(null, new Map([["library-step", "library-step@bbb"], ["own-workflow", "own-workflow@aaa"]]));
  expect(await itemEditAt("project", null, LIBRARY_STEP, CONTENT)).toEqual({ operation: "replace", item_id: "library-step", content: CONTENT, based_on: "aaa" });
  held.set("head", new Map([["library-step", "library-step@ccc"]]));
  expect(await itemEditAt("project", "head", LIBRARY_STEP, CONTENT)).toEqual({ operation: "replace", item_id: "library-step", content: CONTENT, based_on: "ccc" });
  expect(await itemEditAt("project", null, CHOSEN, WORKFLOW)).toEqual({ operation: "derive", source: "own-workflow@aaa", content: WORKFLOW, within: "run@rrr", item_id: "copy" });
});

it("derives again under the same copy ID once the change set holds the copy, which the server continues (Sol R3-1)", async () => {
  held.set("head", new Map([["copy", "copy@ddd"]]));
  expect(await itemEditAt("project", "head", CHOSEN, WORKFLOW)).toEqual({ operation: "derive", source: "own-workflow@aaa", content: WORKFLOW, within: "run@rrr", item_id: "copy" });
  expect(await itemEditAt("project", "head", LIBRARY_STEP, CONTENT)).toMatchObject({ operation: "derive", item_id: "copy" });
});

// Spec: J2-09, ADR-0037 D7: a library's step a form edits outside a Run becomes this project's copy;
// a kind whose copy module B can't continue on a second save (Sol S3) is replaced, never copied.
it("derives a library step outside a Run, and replaces another kind", async () => {
  const step = derivingTargetOf({ itemId: "library-step", reference: "library-step@aaa" }, null);
  expect(await itemEditAt("project", null, step, CONTENT)).toMatchObject({ operation: "derive", source: "library-step@aaa", within: null });
  const artifact = replacingTargetOf({ itemId: "library-artifact", reference: "library-artifact@aaa" });
  expect(await itemEditAt("project", null, artifact, CONTENT)).toEqual({ operation: "replace", item_id: "library-artifact", content: CONTENT, based_on: "aaa" });
});
