// @vitest-environment happy-dom
import i18n from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { ProcessCatalogue, WorkflowDefinition } from "../../../api/content/processDefinitions";
import { useEditorCatalogue } from "./useEditorCatalogue";

/** The added sub-workflow as the server names it in the person's language at each read; a held read answers later. */
const shown = vi.hoisted(() => ({
  name: "Prepare the entry",
  holdNext: false,
  held: [] as ((name: string) => void)[],
}));
const SUB = "0192f0e2-aaaa-7000-8000-000000000002@c0ffee2";
vi.mock("../../../api/content/processItemsApi", () => ({
  readProcessItem: (reference: string) => {
    const answer = (name: string) => ({
      kind: "workflow",
      workflow: { reference, name, description: "", steps: [], exports: {} } satisfies WorkflowDefinition,
    });
    if (!shown.holdNext) return Promise.resolve(answer(shown.name));
    shown.holdNext = false;
    return new Promise((resolve) => {
      shown.held.push((name) => {
        resolve(answer(name));
      });
    });
  },
}));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({
  readAuthoredItem: () =>
    Promise.resolve({
      content: {
        kind: "workflow",
        definition: {
          kind: "workflow",
          name: "Prepare the entry",
          description: "",
          structure: { kind: "sequence" },
          steps: [],
          exports: {},
          derived_from: null,
        },
      },
    }),
}));

afterEach(() => {
  vi.unstubAllGlobals();
  shown.name = "Prepare the entry";
  shown.holdNext = false;
  shown.held = [];
});

const DRAFT = {
  kind: "workflow",
  name: "Fictional",
  description: "",
  structure: { kind: "sequence" },
  steps: [{ key: "prepare", role: "input", workflow: SUB }],
  exports: {},
  derived_from: null,
} as unknown as WorkflowContent;
const BASE = { workflows: new Map(), steps: new Map(), tools: new Map() } as unknown as ProcessCatalogue;

// Spec: P-21 (Sol German names S6): the editor names an added sub-workflow in the person's language, and again after the
// language changes; its read before the change never stays in view.
it("reads the editor's versions again when the person's language changes", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  let names: (string | undefined)[] = [];
  function Editor() {
    const { catalogue } = useEditorCatalogue(DRAFT, BASE, null);
    names = [catalogue.workflows.get(SUB)?.name];
    return null;
  }
  const root = createRoot(document.createElement("div"));
  await act(async () => {
    root.render(createElement(Editor));
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(names).toEqual(["Prepare the entry"]);
  shown.name = "Den Eintrag vorbereiten";
  await act(async () => {
    i18n.emit("languageChanged", "de");
    await Promise.resolve();
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(names).toEqual(["Den Eintrag vorbereiten"]);
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
});

// Spec: P-21 (Sol German names round 4, S6): a read started before the language changed and answered after it is never
// kept; the read in the new language is.
it("keeps the read in the new language when an older one answers late", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  let shownNow: { name: string | undefined; pending: number } = { name: undefined, pending: 0 };
  function Editor() {
    const { catalogue, pending } = useEditorCatalogue(DRAFT, BASE, null);
    shownNow = { name: catalogue.workflows.get(SUB)?.name, pending };
    return null;
  }
  shown.holdNext = true;
  const root = createRoot(document.createElement("div"));
  await act(async () => {
    root.render(createElement(Editor));
    await Promise.resolve();
  });
  shown.name = "Den Eintrag vorbereiten";
  await act(async () => {
    i18n.emit("languageChanged", "de");
    await Promise.resolve();
    await Promise.resolve();
    await Promise.resolve();
  });
  await act(async () => {
    shown.held.forEach((answer) => {
      answer("Prepare the entry");
    });
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(shownNow).toEqual({ name: "Den Eintrag vorbereiten", pending: 0 });
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
});
