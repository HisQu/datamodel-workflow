import { beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../../api/apiSchema";
import { itemEditAt, type ItemTarget } from "./itemEdits";

/** The project's items by commit (`null`: the latest on `main`): item ID → its `VersionRef`. */
const held = new Map<string | null, Map<string, string>>();
/** The stored Workflows by `VersionRef`, as the item read decodes them. */
const stored = new Map<string, unknown>();

vi.mock("../../../api/content/changeSetsApi", () => ({
  itemReferenceAt: (_project: string, commit: string | null, itemId: string) => Promise.resolve(held.get(commit)?.get(itemId) ?? null),
  readChangeSetHead: () => Promise.resolve("head"),
}));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({
  readAuthoredItem: (reference: string) => Promise.resolve({ content: stored.get(reference) ?? null }),
}));

const CONTENT = { kind: "prompt", name: "Fictional prompt", description: "Asks a fictional question.", text: "Ask." } as unknown as ApiSchema<"ItemContent">;
const WORKFLOW = { kind: "workflow", name: "Fictional Workflow", description: "Runs a fictional step.", structure: { kind: "sequence" }, steps: [], exports: {}, derived_from: null } as unknown as ApiSchema<"ItemContent">;
const LIBRARY_STEP: ItemTarget = { itemId: "library-step", base: "library-step@aaa", derivation: { itemId: "copy", within: "root@rrr", chosen: false } };
const CHOSEN: ItemTarget = { itemId: "own-workflow", base: "own-workflow@aaa", derivation: { itemId: "copy", within: "run@rrr", chosen: true } };

beforeEach(() => {
  held.clear();
  stored.clear();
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

it("saves the copy again once the change set holds it, as a retried save does, keeping the source it records", async () => {
  held.set("head", new Map([["copy", "copy@ddd"]]));
  stored.set("copy@ddd", { kind: "workflow", definition: { ...WORKFLOW, derived_from: ["own-workflow@aaa"] } });
  expect(await itemEditAt("project", "head", CHOSEN, WORKFLOW)).toEqual({ operation: "replace", item_id: "copy", content: { ...WORKFLOW, derived_from: ["own-workflow@aaa"] }, based_on: "ddd" });
});

it("without a derivation, a version the project doesn't hold is a replacement the server refuses, as before", async () => {
  const { derivation: _derivation, ...plain } = LIBRARY_STEP;
  expect(await itemEditAt("project", null, plain, CONTENT)).toEqual({ operation: "replace", item_id: "library-step", content: CONTENT, based_on: "aaa" });
});
