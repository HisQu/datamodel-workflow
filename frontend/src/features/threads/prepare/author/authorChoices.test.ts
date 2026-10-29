import type { TFunction } from "i18next";
import { expect, it } from "vitest";
import { editIntent, newItemFormPath, preparedMessage } from "./authorChoices";

const t = ((key: string, values?: Record<string, unknown>) => `${key}${values === undefined ? "" : JSON.stringify(values)}`) as unknown as TFunction;
const base = { projectId: "fictional-project", returnTo: "/workflows/new/step" };

it("makes a new item by hand in its form, and a form's draft goes back to its form", () => {
  expect(newItemFormPath({ ...base, kind: "author", itemKind: "skill", draft: null, name: "" })).toBe("/workflows/new/skill");
  expect(newItemFormPath({ ...base, kind: "author", itemKind: "step", draft: { name: "Draft" }, name: "Draft" })).toBe("/workflows/new/step");
  expect(newItemFormPath({ ...base, kind: "author", itemKind: "prompt", draft: null, name: "" })).toBeNull();
});

it("opens an old form address as the edit by hand, with what it adds to a Workflow", () => {
  const item = { itemKind: "workflow", reference: "wf-1@a", name: "Model" } as const;
  expect(editIntent("fictional-project", item, null)).not.toHaveProperty("way");
  expect(editIntent("fictional-project", item, null, { way: "by_hand", carry: "step-1@b" })).toMatchObject({ kind: "edit", item: "wf-1@a", way: "by_hand", carry: "step-1@b" });
});

it("names the item at its exact version, or carries the draft", () => {
  expect(preparedMessage({ ...base, kind: "edit", itemKind: "step", item: "step-1@a", name: "Annotate" }, t)).toContain('"reference":"step-1@a"');
  expect(preparedMessage({ ...base, kind: "author", itemKind: "step", draft: { name: "Draft" }, name: "Draft" }, t)).toContain("authoring.ask.aboutDraft");
  expect(preparedMessage({ ...base, kind: "author", itemKind: "prompt", draft: null, name: "" }, t)).toContain("authoring.ask.newItem");
});
