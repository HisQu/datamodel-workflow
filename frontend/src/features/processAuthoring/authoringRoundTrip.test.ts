// @vitest-environment happy-dom
import { act, createElement, Fragment, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  decodeProcessItemContent,
  type ArtifactContent,
  type PromptContent,
} from "../../api/content/authoring/processContentDecoders";
import type { CommitBuilder } from "../changeSets/changeSetChoice";
import ArtifactForm from "./artifacts/ArtifactForm";
import type { AuthoringOptions } from "./draft/authoringOptions";
import LabelListForm from "./labelLists/LabelListForm";
import SkillForm from "./skills/SkillForm";
import StepForm from "./steps/StepForm";
import { newStepDefinition } from "./steps/stepDefinitions";

/** What a form last gave its save and the similar-items panel: the forms' side of those seams (each has its own test). */
const observed = vi.hoisted<{
  commits: (() => readonly CommitBuilder[]) | null;
  similar: Record<string, unknown> | null;
}>(() => ({ commits: null, similar: null }));
// Keys as text; a field in one of both languages reads "<field key> · <language>" (WD-1+3 D-9).
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, options?: { field?: string; language?: string }) =>
      key === "authoring.bilingual.field" ? `${options?.field ?? ""} · ${options?.language ?? ""}` : key,
    i18n: { resolvedLanguage: "en" },
  }),
}));
vi.mock("../threads/prepare", () => ({
  useHerePath: () => "/fictional",
  useThreadPreparation: () => ({ prepare: vi.fn() }),
}));
vi.mock("./draft/useDefinitionCheck", () => ({
  useDefinitionCheck: () => ({
    status: "checked",
    problems: [],
    plans: null,
    declaredInputs: null,
    inputFills: null,
    shapes: { status: "checked", shapes: null },
  }),
}));
vi.mock("./draft/DefinitionPanel", () => ({ default: () => null }));
vi.mock("./draft/FieldProblems", () => ({ default: () => null }));
vi.mock("./similar/SimilarItemsPanel", () => ({
  default: (props: Record<string, unknown>) => {
    observed.similar = props;
    return null;
  },
}));
vi.mock("./steps/AgentStepBehaviour", () => ({ default: () => null }));
vi.mock("./steps/ToolStepFields", () => ({ default: () => null }));
// The edited item is the project's own: it is replaced, not copied (`GET /content/items/{ref}/projects`).
vi.mock("../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  readItemShowing: vi.fn().mockResolvedValue({ projectIds: ["fictional-project"], ownProjectId: "fictional-project" }),
}));
vi.mock("./draft/AddToChangeSet", () => ({
  default: (props: { commits: () => readonly CommitBuilder[] }) => {
    observed.commits = props.commits;
    return null;
  },
}));

const ITEM_ID = "0192f0e2-aaaa-7000-8000-000000000001";
const BLOB = "a".repeat(40);
const BASE = { reference: `${ITEM_ID}@${BLOB}`, itemId: ITEM_ID };
const METADATA = {
  lifecycle: { state: "deprecated", reason: "Fictional successor. ", replaced_by: "none" },
  kind_of: "general@1",
} as const;
const OPTIONS: AuthoringOptions = {
  projectId: "fictional-project",
  items: [],
  mainVersion: null,
  catalogue: { status: "failed", error: { kind: "serverUnreachable" } },
  talkSteps: { status: "loaded", value: [] },
};
const ARTIFACT: ArtifactContent = {
  kind: "artifact",
  name: "Fictional letters",
  description: "Explains fictional letters. ",
  media_type: "text/markdown",
  schema: "dmw-markdown/1",
  derived_from: ["source@1"],
  content: "Original **text**.\n",
  ...METADATA,
};
let root: Root;
let container: HTMLDivElement;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  observed.commits = null;
  observed.similar = null;
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  vi.unstubAllGlobals();
});

/** Mounts the element as a new form, so a case that mounts several forms starts each from its own base. */
async function mount(element: ReactElement) {
  mounts += 1;
  await act(async () => {
    root.render(createElement(Fragment, { key: mounts }, element));
    await Promise.resolve();
  });
}
let mounts = 0;

function control(label: string): HTMLInputElement | HTMLTextAreaElement {
  const labelled = [...container.querySelectorAll("label")].find((candidate) => candidate.textContent === label);
  const field =
    labelled === undefined
      ? container.querySelector(`input[aria-label="${label}"], textarea[aria-label="${label}"]`)
      : document.getElementById(labelled.htmlFor);
  if (!(field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement))
    throw new Error(`Missing field: ${label}`);
  return field;
}

async function change(label: string, value: string) {
  const field = control(label);
  await act(async () => {
    const prototype = field instanceof HTMLInputElement ? HTMLInputElement.prototype : HTMLTextAreaElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, "value")?.set?.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

async function savedEdit() {
  const build = observed.commits?.()[0];
  if (build === undefined) throw new Error("Missing save builder");
  return (await build(null))[0];
}

describe("authoring round trips", () => {
  // Spec: B6/TR-b-06 and ADR-0032 D8: a Markdown-only edit preserves the complete stored artifact.
  it("saves only the changed Markdown and prefills the stored description", async () => {
    const decoded = decodeProcessItemContent("artifact", ARTIFACT);
    if (decoded?.kind !== "artifact") throw new Error("fixture");
    await mount(
      createElement(ArtifactForm, {
        projectId: "fictional-project",
        options: OPTIONS,
        base: { ...BASE, content: decoded.definition },
      }),
    );
    expect(control("authoring.artifact.description").value).toBe(ARTIFACT.description);
    await change("authoring.artifact.content", "Changed **text**.\n");
    expect(await savedEdit()).toEqual({
      operation: "replace",
      item_id: ITEM_ID,
      based_on: BLOB,
      content: { ...ARTIFACT, content: "Changed **text**.\n" },
    });
    // Spec: ADR-0032 D8: label-list form updates retain stored lifecycle and kind_of.
    // Spec: B6, reviews.md R-3: a cleared description is none, so the save goes through and the review's shapes say what that means.
    // saves a cleared artifact description as no description.
    {
      const decoded = decodeProcessItemContent("artifact", ARTIFACT);
      if (decoded?.kind !== "artifact") throw new Error("expected an artifact");
      await mount(
        createElement(ArtifactForm, {
          projectId: "fictional-project",
          options: OPTIONS,
          base: { ...BASE, content: decoded.definition },
        }),
      );
      await change("authoring.artifact.description", "");
      const { description: _cleared, ...withoutDescription } = ARTIFACT;
      expect(await savedEdit()).toEqual({
        operation: "replace",
        item_id: ITEM_ID,
        based_on: BLOB,
        content: withoutDescription,
      });
    }
    // Spec: PS-1/B6: authors can supply the description through the artifact form; the server owns its constraints.
    for (const description of [ARTIFACT.description, null, undefined]) {
      const stored = decodeProcessItemContent("artifact", { ...ARTIFACT, description });
      if (stored?.kind !== "artifact") throw new Error("fixture");
      await mount(
        createElement(ArtifactForm, {
          projectId: "fictional-project",
          options: OPTIONS,
          base: { ...BASE, content: stored.definition },
        }),
      );
      expect(control("authoring.artifact.description").value).toBe(description ?? "");
      await change("authoring.artifact.description", "Edited description. ");
      expect(await savedEdit()).toEqual({
        operation: "replace",
        item_id: ITEM_ID,
        based_on: BLOB,
        content: { ...ARTIFACT, description: "Edited description. " },
      });
    }
  });

  // Spec: AU-3 (draft/itemEdits.ts): a new item is saved under the ID its form chose, so a save after another edit is the same item.
  it("saves a new label list as one item across edits", async () => {
    await mount(createElement(LabelListForm, { projectId: "fictional-project", base: null }));
    await change("authoring.labelList.name · English", "Fictional letter labels");
    const first = await savedEdit();
    await change("authoring.labelList.description · English", "For fictional letters.");
    const second = await savedEdit();
    expect(first).toMatchObject({
      operation: "create",
      content: { kind: "label_list", name: "Fictional letter labels", description: "", labels: [] },
    });
    // A create without an ID gets a new one from the server each time.
    const firstId = first?.operation === "create" ? first.item_id : null;
    expect(firstId).toBeTypeOf("string");
    expect(second).toEqual({
      operation: "create",
      intent: "new",
      item_id: firstId,
      content: {
        kind: "label_list",
        name: "Fictional letter labels",
        description: "For fictional letters.",
        labels: [],
      },
    });
  });

  it("keeps label-list metadata when editing its description", async () => {
    const stored = {
      kind: "label_list",
      name: "Fictional labels",
      description: "Original description.",
      labels: [],
      ...METADATA,
    };
    const decoded = decodeProcessItemContent("label_list", stored);
    if (decoded?.kind !== "label_list") throw new Error("fixture");
    await mount(
      createElement(LabelListForm, { projectId: "fictional-project", base: { ...BASE, content: decoded.definition } }),
    );
    await change("authoring.labelList.description · English", "Changed description.");
    expect(await savedEdit()).toEqual({
      operation: "replace",
      item_id: ITEM_ID,
      based_on: BLOB,
      content: { ...stored, description: "Changed description." },
    });
  });

  // Spec: ADR-0032 D8: form edits preserve every step kind's unedited metadata and declarations.
  it.each(["agent", "human", "tool", "talk"] as const)("keeps %s step metadata when editing its name", async (kind) => {
    const stored = {
      ...newStepDefinition(kind, "Fictional step", "Explains fictional letters."),
      ...METADATA,
      types: ["urn:fictional:SpecialStep"],
      declared_inputs: [],
      declared_outputs: [],
    };
    const decoded = decodeProcessItemContent("step", { kind: "step", definition: stored });
    if (decoded?.kind !== "step") throw new Error("fixture");
    // The project's own step, on main: its edit replaces it rather than deriving a copy (ADR-0037 D7).
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          Response.json({ total_item_count: 1, items: [{ item_id: ITEM_ID, reference: BASE.reference }] }),
        ),
    );
    await mount(
      createElement(StepForm, {
        projectId: "fictional-project",
        options: OPTIONS,
        base: { ...BASE, definition: decoded.definition },
      }),
    );
    await change("authoring.step.name · English", "Changed name");
    expect(await savedEdit()).toEqual({
      operation: "replace",
      item_id: ITEM_ID,
      based_on: BLOB,
      content: { kind: "step", definition: { ...stored, name: "Changed name" } },
    });
  });

  // Spec: PS-1/B6: a prompt copied in the agent-step form starts with its stored description and saves edits to it.
  it("prefills a copied prompt's description and saves the edited description with the new prompt", async () => {
    const stored: PromptContent = {
      kind: "prompt",
      name: "Fictional prompt",
      text: "Original prompt.\n",
      description: "Stored prompt description. ",
      ...METADATA,
    };
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          Response.json({ reference: "prompt@1", kind: "prompt", name: stored.name, definition: stored }),
        ),
    );
    const step = newStepDefinition("agent", "Fictional step", "Explains fictional letters.");
    if (step.kind !== "agent") throw new Error("fixture");
    await mount(
      createElement(StepForm, {
        projectId: "fictional-project",
        options: OPTIONS,
        base: { ...BASE, definition: { ...step, prompt: "prompt@1" } },
      }),
    );
    const newPrompt = [...container.querySelectorAll("label")]
      .find((label) => label.textContent === "authoring.step.agent.newPrompt")
      ?.querySelector("input");
    expect(newPrompt).toBeDefined();
    await act(async () => {
      newPrompt?.click();
      await Promise.resolve();
    });
    expect(control("authoring.step.agent.promptDescription").value).toBe(stored.description);
    await change("authoring.step.agent.promptDescription", "Edited prompt description. ");
    await change("authoring.step.agent.promptText", "Changed prompt.\n");
    expect(await savedEdit()).toMatchObject({
      operation: "create",
      content: {
        kind: "prompt",
        name: "Fictional step",
        description: "Edited prompt description. ",
        text: "Changed prompt.\n",
      },
    });
  });

  // Spec: WD-1+3 D-2: a step's own agent instructions are a pinned prompt, kept through other edits; new ones are written first, then the step pins the version written.
  it("keeps a step's own agent instructions and saves new ones before the step that pins them", async () => {
    const step = newStepDefinition("agent", "Fictional step", "Explains fictional letters.");
    if (step.kind !== "agent") throw new Error("fixture");
    const decoded = decodeProcessItemContent("step", {
      kind: "step",
      definition: { ...step, prompt: "prompt@1", agent_instructions: "instructions@1" },
    });
    if (decoded?.kind !== "step") throw new Error("fixture");
    // A fresh response per request: the form reads the listing more than once.
    const listing = (items: { item_id: string; reference: string }[]) =>
      vi.fn().mockImplementation(() => Promise.resolve(Response.json({ total_item_count: items.length, items })));
    vi.stubGlobal("fetch", listing([{ item_id: ITEM_ID, reference: BASE.reference }]));
    await mount(
      createElement(StepForm, {
        projectId: "fictional-project",
        options: OPTIONS,
        base: { ...BASE, definition: decoded.definition },
      }),
    );
    await change("authoring.step.name · English", "Changed name");
    expect(await savedEdit()).toMatchObject({
      operation: "replace",
      content: { definition: { name: "Changed name", agent_instructions: "instructions@1" } },
    });

    const newInstructions = [...container.querySelectorAll("label")]
      .filter((label) => label.textContent === "authoring.step.agent.newPrompt")[1]
      ?.querySelector("input");
    await act(async () => {
      newInstructions?.click();
      await Promise.resolve();
    });
    const [writePrompts, writeStep] = observed.commits?.() ?? [];
    const [created] = (await writePrompts?.(null)) ?? [];
    if (created?.operation !== "create" || typeof created.item_id !== "string")
      throw new Error("Expected the new instructions to be written first");
    expect(created.content).toMatchObject({ kind: "prompt", name: "authoring.step.agent.instructionsName" });
    const written = `${created.item_id}@${"b".repeat(40)}`;
    vi.stubGlobal(
      "fetch",
      listing([
        { item_id: ITEM_ID, reference: BASE.reference },
        { item_id: created.item_id, reference: written },
      ]),
    );
    expect(await writeStep?.("c".repeat(40))).toMatchObject([
      { operation: "replace", content: { definition: { prompt: "prompt@1", agent_instructions: written } } },
    ]);
  });
});

// Spec: processes.md, Reuse first: new step, artifact, skill and label-list forms show similar existing items, by name and description, while the author types.
describe("authoring similarity", () => {
  const listContent = { kind: "label_list" as const, name: "", description: "", labels: [] };
  it.each([
    // A step's name and description are written in both languages; the English column is its own text.
    {
      kind: "step",
      form: () => createElement(StepForm, { projectId: "fictional-project", options: OPTIONS, base: null }),
      field: "step",
      column: " · English",
      passed: {},
    },
    {
      kind: "artifact",
      form: () => createElement(ArtifactForm, { projectId: "fictional-project", options: OPTIONS, base: null }),
      field: "artifact",
      column: "",
      passed: {},
    },
    {
      kind: "skill",
      form: () => createElement(SkillForm, { projectId: "fictional-project", options: OPTIONS }),
      field: "skill",
      column: "",
      passed: {},
    },
    // A label list being edited leaves itself out of what it is like.
    {
      kind: "label_list",
      form: () =>
        createElement(LabelListForm, { projectId: "fictional-project", base: { ...BASE, content: listContent } }),
      field: "labelList",
      column: " · English",
      passed: { excludeItemId: ITEM_ID },
    },
  ])("gives the similar search what is typed into the $kind form", async ({ kind, form, field, column, passed }) => {
    await mount(form());
    await change(`authoring.${field}.name${column}`, "fictional-letters");
    await change(`authoring.${field}.description${column}`, "Find people");
    expect(observed.similar).toMatchObject({
      projectId: "fictional-project",
      kind,
      name: "fictional-letters",
      description: "Find people",
      ...passed,
    });
  });
});
