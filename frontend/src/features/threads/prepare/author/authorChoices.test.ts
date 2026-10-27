import type { TFunction } from "i18next";
import { expect, it } from "vitest";
import { byHandPath, preparedMessage } from "./authorChoices";

const t = ((key: string, values?: Record<string, unknown>) => `${key}${values === undefined ? "" : JSON.stringify(values)}`) as unknown as TFunction;
const base = { projectId: "fictional-project", returnTo: "/workflows/new/step" };

it("makes an item by hand in its form, and a form's draft goes back to its form", () => {
  expect(byHandPath({ ...base, kind: "edit", itemKind: "step", item: "step-1@a", name: "Annotate" })).toBe("/items/step-1@a/edit");
  expect(byHandPath({ ...base, kind: "edit", itemKind: "workflow", item: "wf-1@a", name: "Model" })).toBe("/workflows/wf-1@a?mode=edit");
  expect(byHandPath({ ...base, kind: "edit", itemKind: "prompt", item: "p-1@a", name: "Prompt" })).toBeNull();
  expect(byHandPath({ ...base, kind: "author", itemKind: "skill", draft: null, name: "" })).toBe("/workflows/new/skill");
  expect(byHandPath({ ...base, kind: "author", itemKind: "step", draft: { name: "Draft" }, name: "Draft" })).toBe("/workflows/new/step");
  expect(byHandPath({ ...base, kind: "author", itemKind: "prompt", draft: null, name: "" })).toBeNull();
});

it("names the item at its exact version, or carries the draft", () => {
  expect(preparedMessage({ ...base, kind: "edit", itemKind: "step", item: "step-1@a", name: "Annotate" }, t)).toContain('"reference":"step-1@a"');
  expect(preparedMessage({ ...base, kind: "author", itemKind: "step", draft: { name: "Draft" }, name: "Draft" }, t)).toContain("authoring.ask.aboutDraft");
  expect(preparedMessage({ ...base, kind: "author", itemKind: "prompt", draft: null, name: "" }, t)).toContain("authoring.ask.newItem");
});
