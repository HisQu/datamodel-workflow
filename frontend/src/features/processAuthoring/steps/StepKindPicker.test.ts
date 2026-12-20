// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { holdProcessTerms } from "../../../api/content/processTermWords";
import { processTerm } from "../../../api/content/processTerms";
import type { ProcessTerm } from "../../../api/generated/processVocabulary";
import i18n from "../../../i18n";
import type * as Workspace from "../../../shell/workspace";
import type { AuthoringOptions } from "../draft/authoringOptions";
import StepForm from "./StepForm";

vi.mock("../../../shell/workspace", async (original) => ({
  ...(await original<typeof Workspace>()),
  useWorkspace: () => ({ open: vi.fn() }),
  usePaneQuery: () => [new URLSearchParams(), vi.fn()],
}));
vi.mock("../draft/useDefinitionCheck", () => ({
  useDefinitionCheck: () => ({
    status: "checked",
    problems: [],
    plans: null,
    declaredInputs: null,
    inputFills: null,
    shapes: { status: "checked", shapes: null },
  }),
}));
vi.mock("../draft/DefinitionPanel", () => ({ default: () => null }));
vi.mock("../draft/FieldProblems", () => ({ default: () => null }));
vi.mock("../similar/SimilarItemsPanel", () => ({ default: () => null }));
vi.mock("../draft/AddToChangeSet", () => ({ default: () => null }));
vi.mock("./AgentStepBehaviour", () => ({ default: () => null }));
vi.mock("./ToolStepFields", () => ({ default: () => null }));

const OPTIONS: AuthoringOptions = {
  projectId: "fictional-project",
  items: [],
  mainVersion: null,
  catalogue: { status: "failed", error: { kind: "serverUnreachable" } },
  talkSteps: { status: "loaded", value: [] },
};
const served = (name: ProcessTerm, en: string, de: string) => ({
  iri: processTerm(name),
  labels: [
    { text: en, language: "en" },
    { text: de, language: "de" },
  ],
  definitions: [],
});

// Fictional words in the shape of `GET /content/process-terms`, so the test shows where the picker's words come from.
beforeAll(() => {
  holdProcessTerms({
    core: "dmw-process fictional",
    terms: [
      served("ToolStepDefinition", "served tool step", "gelieferter Werkzeugschritt"),
      served("AgentStepDefinition", "served agent step", "gelieferter Agentenschritt"),
      served("HumanStepDefinition", "served person step", "gelieferter Personenschritt"),
    ],
    itemKinds: {},
    stepKinds: {
      tool: processTerm("ToolStepDefinition"),
      agent: processTerm("AgentStepDefinition"),
      human: processTerm("HumanStepDefinition"),
    },
    stepKindAxes: {},
  });
});

let root: Root;
let container: HTMLDivElement;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await i18n.changeLanguage("de");
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

// Spec: docs/vocabulary-review-2026-11-03.md row 27, decided 3 Nov: the step kind picker says Personenschritt, as the
// rest of the app does; the ontology's display words own the kinds' names (V23, F95), and the web app keeps no copy.
it("offers the step kinds by the words the process ontology serves, in the user's language", async () => {
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(StepForm, { projectId: "fictional-project", options: OPTIONS, base: null }),
      ),
    );
    await Promise.resolve();
  });
  const picker = container.querySelector('[role="radiogroup"], [role="group"]');
  const choices = [...(picker ?? container).querySelectorAll("button, [role='radio']")].map((choice) =>
    choice.textContent.trim(),
  );
  expect(choices).toEqual(["Gelieferter Werkzeugschritt", "Gelieferter Agentenschritt", "Gelieferter Personenschritt"]);
});
