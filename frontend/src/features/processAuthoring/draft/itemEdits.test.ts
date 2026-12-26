import { beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../../api/apiSchema";
import { derivingTargetOf, itemEditAt, replacingTargetOf, type ItemTarget } from "./itemEdits";

/** The project's items by commit (`null`: the latest on `main`): item ID → its `VersionRef`. */
const held = new Map<string | null, Map<string, string>>();

vi.mock("../../../api/content/changeSetsApi", () => ({
  itemReferenceAt: (_project: string, commit: string | null, itemId: string) =>
    Promise.resolve(held.get(commit)?.get(itemId) ?? null),
  readChangeSetHead: () => Promise.resolve("head"),
}));
/** The project holding each item version (`GET /content/items/{ref}/projects`); others are a library's the person can't read. */
const owners = new Map<string, string>();
vi.mock("../../../api/content/itemsApi", () => ({
  readItemShowing: (reference: string) =>
    Promise.resolve({ projectIds: ["project"], ownProjectId: owners.get(reference) ?? null }),
}));

const CONTENT = {
  kind: "prompt",
  name: "Fictional prompt",
  description: "Asks a fictional question.",
  text: "Ask.",
} as unknown as ApiSchema<"ItemContent">;
const WORKFLOW = {
  kind: "workflow",
  name: "Fictional Workflow",
  description: "Runs a fictional step.",
  structure: { kind: "sequence" },
  steps: [],
  exports: {},
  derived_from: null,
} as unknown as ApiSchema<"ItemContent">;
const LIBRARY_STEP: ItemTarget = {
  itemId: "library-step",
  base: "library-step@aaa",
  derivation: { itemId: "copy", within: "root@rrr", chosen: false },
};
const CHOSEN: ItemTarget = {
  itemId: "own-workflow",
  base: "own-workflow@aaa",
  derivation: { itemId: "copy", within: "run@rrr", chosen: true },
};

beforeEach(() => {
  held.clear();
  owners.clear();
});

it("derives a version the project holds neither in the change set nor on main, within the Workflow it is changed in (ADR-0037 D7)", async () => {
  expect(await itemEditAt("project", "head", LIBRARY_STEP, CONTENT)).toEqual({
    operation: "derive",
    source: "library-step@aaa",
    content: CONTENT,
    within: "root@rrr",
    item_id: "copy",
    intent: "new",
  });
  expect(await itemEditAt("project", null, LIBRARY_STEP, CONTENT)).toMatchObject({ operation: "derive" });
  // Spec: J2-09, ADR-0037 D7: a library's step a form edits outside a Run becomes this project's copy.
  // derives a library step outside a Run.
  {
    const step = derivingTargetOf({ itemId: "library-step", reference: "library-step@aaa" }, null);
    expect(await itemEditAt("project", null, step, CONTENT)).toMatchObject({
      operation: "derive",
      source: "library-step@aaa",
      within: null,
    });
  }
});

it("replaces the project's own item where it is, unless the person chose to derive it (F33)", async () => {
  held.set(
    null,
    new Map([
      ["library-step", "library-step@bbb"],
      ["own-workflow", "own-workflow@aaa"],
    ]),
  );
  expect(await itemEditAt("project", null, LIBRARY_STEP, CONTENT)).toEqual({
    operation: "replace",
    item_id: "library-step",
    content: CONTENT,
    based_on: "aaa",
  });
  // Content.md D-17: it names the version the person read, not the one the change set holds, so the server can refuse.
  held.set("head", new Map([["library-step", "library-step@ccc"]]));
  expect(await itemEditAt("project", "head", LIBRARY_STEP, CONTENT)).toEqual({
    operation: "replace",
    item_id: "library-step",
    content: CONTENT,
    based_on: "aaa",
  });
  expect(await itemEditAt("project", null, CHOSEN, WORKFLOW)).toEqual({
    operation: "derive",
    source: "own-workflow@aaa",
    content: WORKFLOW,
    within: "run@rrr",
    item_id: "copy",
    intent: "new",
  });
  // Its own item is replaced even while it waits unmerged in another change set, never copied (Sol R1 S3).
  // replaces an item of another kind the project holds itself.
  {
    owners.set("own-artifact@aaa", "project");
    const artifact = replacingTargetOf({ itemId: "own-artifact", reference: "own-artifact@aaa" });
    expect(await itemEditAt("project", null, artifact, CONTENT)).toEqual({
      operation: "replace",
      item_id: "own-artifact",
      content: CONTENT,
      based_on: "aaa",
    });
  }
});

// Spec: Sol R3-1 and review of E3 round 3 (3): saved again, the derivation continues its own copy and says so; Content
// refuses a derivation saved as new onto a copy it holds.
it("derives again under the same copy ID once the change set holds the copy, saying it continues it", async () => {
  held.set("head", new Map([["copy", "copy@ddd"]]));
  expect(await itemEditAt("project", "head", CHOSEN, WORKFLOW)).toEqual({
    operation: "derive",
    source: "own-workflow@aaa",
    content: WORKFLOW,
    within: "run@rrr",
    item_id: "copy",
    intent: "continue",
  });
  expect(await itemEditAt("project", "head", LIBRARY_STEP, CONTENT)).toMatchObject({
    operation: "derive",
    item_id: "copy",
  });
});

// Spec: IM-PROJECTS (24 Nov, "man kann DMW items aber nehmen und davon ausgehen neue items erstellen"), audit E3:
// a library's artifact or tool is never replaced where the project can't change it; it becomes the project's own new
// item, and a later save of the same form changes that copy, in the change set or on main once merged.
it("saves a library item of another kind as the project's own copy, and changes that copy when saved again", async () => {
  const artifact = replacingTargetOf({ itemId: "library-artifact", reference: "library-artifact@aaa" });
  const copy = artifact.base === null ? "" : (artifact.copyAs ?? "");
  expect(await itemEditAt("project", null, artifact, CONTENT)).toEqual({
    operation: "create",
    item_id: copy,
    intent: "new",
    content: CONTENT,
  });
  // An artifact's copy names its source among the artifacts it derives from (Sol R1 S4).
  const sourced = { kind: "artifact", derived_from: ["other@bbb"] } as unknown as ApiSchema<"ItemContent">;
  expect(await itemEditAt("project", null, artifact, sourced)).toMatchObject({
    operation: "create",
    content: { derived_from: ["other@bbb", "library-artifact@aaa"] },
  });
  held.set("head", new Map([[copy, `${copy}@ddd`]]));
  expect(await itemEditAt("project", "head", artifact, CONTENT)).toEqual({
    operation: "replace",
    item_id: copy,
    content: CONTENT,
    based_on: null,
  });
  // Saved again, as after a failed Thread answer, the copy still names its source (Sol R2-2).
  expect(await itemEditAt("project", "head", artifact, sourced)).toMatchObject({
    operation: "replace",
    content: { derived_from: ["other@bbb", "library-artifact@aaa"] },
  });
  held.set("head", new Map());
  held.set(null, new Map([[copy, `${copy}@eee`]]));
  expect(await itemEditAt("project", "head", artifact, CONTENT)).toEqual({
    operation: "replace",
    item_id: copy,
    content: CONTENT,
    based_on: null,
  });
});
