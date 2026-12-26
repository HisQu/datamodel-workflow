import type { TFunction } from "i18next";
import { expect, it } from "vitest";
import { askFromForm, defaultWay, editIntent, preparedMessage } from "./authorChoices";

const t = ((key: string, values?: Record<string, unknown>) =>
  `${key}${values === undefined ? "" : JSON.stringify(values)}`) as unknown as TFunction;
const base = { projectId: "fictional-project", returnTo: "/workflows/new/step" };

// Spec: F37 offers a new item by agent or by hand; the way chosen first is one that can work here (R-15, T-14).
it("makes a new item with the agent where it can propose the kind, else by hand where there is a form", () => {
  const made = { ...base, kind: "author", itemKind: "workflow", draft: null, name: "" } as const;
  expect(defaultWay(made, true, true)).toBe("with_the_agent");
  expect(defaultWay(made, false, true)).toBe("by_hand");
  expect(defaultWay({ ...made, itemKind: "prompt" }, false, false)).toBe("with_the_agent");
});

it("changes an item by hand where the caller asks for no way and the agent can't propose its kind", () => {
  const item = { itemKind: "capability_overrides", reference: "overrides-1@a", name: "Fictional" } as const;
  expect(defaultWay(editIntent("fictional-project", item, null), false, true)).toBe("by_hand");
  expect(defaultWay(editIntent("fictional-project", item, null), true, true)).toBe("with_the_agent");
});

it("keeps the way the caller asked for, a form's draft being brought to the agent", () => {
  const item = { itemKind: "step", reference: "step-1@a", name: "Fictional" } as const;
  expect(defaultWay(editIntent("fictional-project", item, null, { way: "with_the_agent" }), false, true)).toBe(
    "with_the_agent",
  );
  expect(defaultWay(editIntent("fictional-project", item, null, { way: "by_hand" }), true, true)).toBe("by_hand");
  expect(
    defaultWay({ ...base, kind: "author", itemKind: "step", draft: { name: "Draft" }, name: "Draft" }, false, true),
  ).toBe("with_the_agent");
});

it("opens an old form address as the edit by hand, with what it adds to a Workflow", () => {
  const item = { itemKind: "workflow", reference: "wf-1@a", name: "Model" } as const;
  expect(editIntent("fictional-project", item, null)).not.toHaveProperty("way");
  expect(editIntent("fictional-project", item, null, { way: "by_hand", carry: "step-1@b" })).toMatchObject({
    kind: "edit",
    item: "wf-1@a",
    way: "by_hand",
    carry: "step-1@b",
  });
});

// Spec: the brief of 25 Nov (Johannes, 14:16, "such defects can compeltely kill the useability of the platform"): asking
// the agent from a form carries what the person is editing now, unsaved edits included; a stored item's pinned version
// stays named beside it, and the agent's way is the one asked for, so no way by hand leaves the draft behind.
it("asks the agent from a stored item's form with its pinned version and the form's draft, unsaved edits included", () => {
  const draft = { name: "Annotate", description: "Unsaved description" };
  const asked = askFromForm("fictional-project", "/items/step-1@a", "step", "Annotate", "step-1@a", draft, null);
  expect(asked).toMatchObject({ kind: "edit", item: "step-1@a", way: "with_the_agent", draft });
  const message = preparedMessage(asked, t);
  expect(message).toContain("authoring.ask.aboutItemDraft");
  expect(message).toContain('"reference":"step-1@a"');
  expect(message).toContain("Unsaved description");
  // A new item has no version yet: its draft is all there is.
  expect(askFromForm("fictional-project", "/workflows/new/skill", "skill", "", null, draft, null)).toMatchObject({
    kind: "author",
    draft,
  });
  // Spec: the orchestrator's decision of 26 Nov on the walk's question: the form's save target, as Content decides it
  // (E3) and the form shows it, goes along, so the agent proposes what the form would save instead of asking where.
  // tells the agent where the form saves the draft: a copy in this project, or the next version of the project's item.
  {
    const draft = { name: "Process item formats", description: "Unsaved description" };
    const copied = askFromForm(
      "fictional-project",
      "/items/artifact-1@a",
      "artifact",
      "Process item formats",
      "artifact-1@a",
      draft,
      "Letters of Sonstwo",
    );
    expect(copied).toMatchObject({ saveAs: "copy" });
    expect(preparedMessage(copied, t)).toContain('"target":"authoring.ask.saveAsCopy"');
    const own = askFromForm(
      "fictional-project",
      "/items/artifact-1@a",
      "artifact",
      "Process item formats",
      "artifact-1@a",
      draft,
      null,
    );
    expect(preparedMessage(own, t)).toContain('"target":"authoring.ask.saveAsChange"');
  }
});

it("names the item at its exact version, or carries the draft", () => {
  expect(preparedMessage({ ...base, kind: "edit", itemKind: "step", item: "step-1@a", name: "Annotate" }, t)).toContain(
    '"reference":"step-1@a"',
  );
  expect(
    preparedMessage({ ...base, kind: "author", itemKind: "step", draft: { name: "Draft" }, name: "Draft" }, t),
  ).toContain("authoring.ask.aboutDraft");
  expect(preparedMessage({ ...base, kind: "author", itemKind: "prompt", draft: null, name: "" }, t)).toContain(
    "authoring.ask.newItem",
  );
});
