// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ArtifactForm from "../artifacts/ArtifactForm";
import type { AuthoringOptions } from "../draft/authoringOptions";
import LabelListForm from "../labelLists/LabelListForm";
import SkillForm from "../skills/SkillForm";
import StepForm from "../steps/StepForm";

/** What a form last gave the similar-items panel: the forms' side of their seam with it (the panel has its own test). */
const observed = vi.hoisted(() => ({ props: null as Record<string, unknown> | null }));
vi.mock("./SimilarItemsPanel", () => ({ default: (props: Record<string, unknown>) => { observed.props = props; return null; } }));
vi.mock("../../threads/prepare", () => ({ useThreadPreparation: () => ({ prepare: () => undefined }), useHerePath: () => "/workflows" }));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../draft/useDefinitionCheck", () => ({ useDefinitionCheck: () => ({ status: "checked", problems: [], shapes: { status: "checked", shapes: null } }) }));
vi.mock("../draft/DefinitionPanel", () => ({ default: () => null }));
vi.mock("../draft/AddToChangeSet", () => ({ default: () => null }));
vi.mock("../draft/FieldProblems", () => ({ default: () => null }));
vi.mock("../steps/ToolStepFields", () => ({ default: () => null }));
vi.mock("../artifacts/GlossaryTable", () => ({ default: () => null }));

const options: AuthoringOptions = { projectId: "project", items: [], mainVersion: null, catalogue: { status: "failed", error: { kind: "serverUnreachable" } } };
const editedList = { reference: `list@${"a".repeat(40)}`, itemId: "list", content: { kind: "label_list" as const, name: "", description: "", labels: [] } };
let root: Root;
let container: HTMLDivElement;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  observed.props = null;
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  act(() => { root.unmount(); });
  container.remove();
  vi.unstubAllGlobals();
});

/** Types `value` into the field labelled `label`, as a person does. */
async function type(label: string, value: string) {
  const labelled = [...container.querySelectorAll("label")].find((candidate) => candidate.textContent === label);
  const field = labelled === undefined ? null : document.getElementById(labelled.htmlFor);
  if (!(field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement)) throw new Error(`Missing field: ${label}`);
  await act(async () => {
    Object.getOwnPropertyDescriptor(field instanceof HTMLInputElement ? HTMLInputElement.prototype : HTMLTextAreaElement.prototype, "value")?.set?.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

// Spec: processes.md, Reuse first: new step, artifact, skill and label-list forms show similar existing items while the author types.
describe("authoring similarity integration", () => {
  it.each([
    { kind: "step", form: () => createElement(StepForm, { projectId: "project", options, base: null }), name: "authoring.step.name", description: "authoring.step.description", passed: {} },
    // An artifact is searched by its name.
    { kind: "artifact", form: () => createElement(ArtifactForm, { projectId: "project", options, base: null }), name: "authoring.artifact.name", description: null, passed: {} },
    { kind: "skill", form: () => createElement(SkillForm, { projectId: "project", options }), name: "authoring.skill.name", description: "authoring.skill.description", passed: {} },
    // A label list being edited leaves itself out of what it is like.
    { kind: "label_list", form: () => createElement(LabelListForm, { projectId: "project", base: editedList }), name: "authoring.labelList.name", description: "authoring.labelList.description", passed: { excludeItemId: "list" } },
  ])("gives the similar search what is typed into the $kind form", async ({ kind, form, name, description, passed }) => {
    await act(async () => { root.render(form()); await Promise.resolve(); });
    await type(name, "fictional-letters");
    if (description !== null) await type(description, "Find people");
    expect(observed.props).toMatchObject({ projectId: "project", kind, name: "fictional-letters", ...(description === null ? {} : { description: "Find people" }), ...passed });
  });
});
