import { beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../../api/apiSchema";
import { itemEditAt, type ItemTarget } from "./itemEdits";

/** The project's items by commit (`null`: the latest on `main`): item ID → its `VersionRef`. */
const held = new Map<string | null, Map<string, string>>();

vi.mock("../../../api/content/changeSetsApi", () => ({
  itemReferenceAt: (_project: string, commit: string | null, itemId: string) => Promise.resolve(held.get(commit)?.get(itemId) ?? null),
  readChangeSetHead: () => Promise.resolve("head"),
}));

const CONTENT = { kind: "prompt", name: "Fictional prompt", description: "Asks a fictional question.", text: "Ask." } as unknown as ApiSchema<"ItemContent">;
const LIBRARY_STEP: ItemTarget = { itemId: "library-step", base: "library-step@aaa", derivation: { itemId: "copy", within: "root@rrr" } };

beforeEach(() => {
  held.clear();
});

it("derives a version the project holds neither in the change set nor on main, within the Workflow it is changed in (ADR-0037 D7)", async () => {
  expect(await itemEditAt("project", "head", LIBRARY_STEP, CONTENT)).toEqual({ operation: "derive", source: "library-step@aaa", content: CONTENT, within: "root@rrr", item_id: "copy" });
  expect(await itemEditAt("project", null, LIBRARY_STEP, CONTENT)).toMatchObject({ operation: "derive" });
});

it("replaces the project's own item where it is, so a derivation never copies one the project holds", async () => {
  held.set(null, new Map([["library-step", "library-step@bbb"]]));
  expect(await itemEditAt("project", null, LIBRARY_STEP, CONTENT)).toEqual({ operation: "replace", item_id: "library-step", content: CONTENT, based_on: "aaa" });
  held.set("head", new Map([["library-step", "library-step@ccc"]]));
  expect(await itemEditAt("project", "head", LIBRARY_STEP, CONTENT)).toEqual({ operation: "replace", item_id: "library-step", content: CONTENT, based_on: "ccc" });
});

it("without a derivation, a version the project doesn't hold is a replacement the server refuses, as before", async () => {
  const { derivation: _derivation, ...plain } = LIBRARY_STEP;
  expect(await itemEditAt("project", null, plain, CONTENT)).toEqual({ operation: "replace", item_id: "library-step", content: CONTENT, based_on: "aaa" });
});
