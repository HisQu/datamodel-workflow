import { createElement } from "react";
import type * as ReactModule from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ArtifactForm from "../artifacts/ArtifactForm";
import LabelListForm from "../labelLists/LabelListForm";
import SkillForm from "../skills/SkillForm";
import StepForm from "../steps/StepForm";
import type { AuthoringOptions } from "../draft/authoringOptions";

const observed = vi.hoisted(() => ({ props: null as Record<string, unknown> | null }));
// Give each form a typed name/description draft, as after editing its About fields.
vi.mock("../../threads/prepare", () => ({ useThreadPreparation: () => ({ prepare: () => undefined }), useHerePath: () => "/workflows" }));
vi.mock("react", async (original) => {
  const react = await original<typeof ReactModule>();
  return { ...react, useState: (initial: unknown) => react.useState(() => {
    const value: unknown = typeof initial === "function" ? (initial as () => unknown)() : initial;
    return typeof value === "object" && value !== null && "name" in value ? { ...value, name: "Fictional letters", ...("description" in value ? { description: "Find people" } : {}) } : value;
  }) };
});
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("./SimilarItemsPanel", () => ({ default: (props: Record<string, unknown>) => { observed.props = props; return null; } }));
vi.mock("../draft/useDefinitionCheck", () => ({ useDefinitionCheck: () => ({ status: "checked", problems: [], shapes: { status: "checked", shapes: null } }) }));
vi.mock("../draft/UnsavedDraftGuard", () => ({ default: () => null }));
vi.mock("../draft/DefinitionPanel", () => ({ default: () => null }));
vi.mock("../draft/AddToChangeSet", () => ({ default: () => null }));
vi.mock("../draft/FieldProblems", () => ({ default: () => null }));
vi.mock("../steps/ToolStepFields", () => ({ default: () => null }));
vi.mock("../shared/MarkdownField", () => ({ default: () => null }));
vi.mock("../artifacts/GlossaryTable", () => ({ default: () => null }));

const options: AuthoringOptions = { projectId: "project", items: [], mainVersion: null, catalogue: { status: "failed", error: { kind: "serverUnreachable" } } };
beforeEach(() => { observed.props = null; });
describe("authoring similarity integration", () => {
  it("passes the edited step name and description", () => {
    renderToStaticMarkup(createElement(StepForm, { projectId: "project", options, base: null }));
    expect(observed.props).toMatchObject({ projectId: "project", kind: "step", name: "Fictional letters", description: "Find people" });
  });
  it("searches artifacts by their name (the artifact format has no description)", () => {
    renderToStaticMarkup(createElement(ArtifactForm, { projectId: "project", options, base: null }));
    expect(observed.props).toMatchObject({ projectId: "project", kind: "artifact", name: "Fictional letters" });
  });
  it("passes the skill name and description", () => {
    renderToStaticMarkup(createElement(SkillForm, { projectId: "project", options }));
    expect(observed.props).toMatchObject({ projectId: "project", kind: "skill", name: "Fictional letters", description: "Find people" });
  });
  it("passes label-list text and excludes its own identity when editing", () => {
    const base = { reference: `list@${"a".repeat(40)}`, itemId: "list", content: { kind: "label_list" as const, name: "", description: "", labels: [] } };
    renderToStaticMarkup(createElement(LabelListForm, { projectId: "project", base }));
    expect(observed.props).toMatchObject({ projectId: "project", kind: "label_list", name: "Fictional letters", description: "Find people", excludeItemId: "list" });
  });
});
