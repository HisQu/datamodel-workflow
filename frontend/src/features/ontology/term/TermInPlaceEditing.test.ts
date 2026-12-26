// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { commitItemEdits, proposeItemEdits } from "../../../api/content/changeSetsApi";
import { answerHumanStep } from "../../../api/threads/threadsApi";
import { startEdit } from "../../threads/prepare/startCommands";
import { allowing } from "../../../api/access/decisionFixtures";
import type { OntologyModule, TermDetails } from "../../../api/content/ontologyApi";
import type { ContentVersion } from "../../../api/content/workflowsApi";
import i18n from "../../../i18n";
import { ProjectContext, type ProjectContextValue } from "../../../projects/projectContext";
import { UiErrorException } from "../../../errors/uiError";
import { listModelVersions } from "../modelVersions";
import OntologyPage from "../OntologyPage";
import TermsPage from "../page/TermsPage";
import { TermDetailsView } from "./TermDetailCard";

vi.mock("../../../shell/workspace", async (original) => ({
  ...(await original()),
  useWorkspace: () => ({ split: { isOpen: true, open: vi.fn() } }),
}));
vi.mock("../../changeSets/ChangeSetPicker", () => ({ default: () => null }));
vi.mock("../../discussion/DiscussionPanel", () => ({ default: () => null }));
vi.mock("../../../api/content/changeSetsApi", async (original) => ({
  ...(await original<object>()),
  proposeItemEdits: vi.fn(() => Promise.resolve({ kind: "proposed", changeSetId: "fictional-change-set" })),
  commitItemEdits: vi.fn(),
  readChangeSetHead: vi.fn(() => Promise.resolve("head-1")),
}));
const keys = vi.hoisted(() => ({ next: 0 }));
vi.mock("../../../api/threads/threadsApi", () => ({
  answerHumanStep: vi.fn(() => Promise.resolve({})),
  newClientKey: () => `key-${String(++keys.next)}`,
}));
vi.mock("../../threads/prepare/startCommands", () => ({
  startEdit: vi.fn(() => Promise.resolve({ threadId: "edit-thread", entry: 2 })),
}));
vi.mock("../../threads/prepare/shippedWorkflow", () => ({
  readShippedWorkflow: vi.fn(() => Promise.resolve({ workflow: { reference: "edit@1" }, contentVersion: "project@1" })),
}));

// The Data model page round the term reads its versions itself and shows this one term; its header's readings wait.
vi.mock("../modelVersions", async (original) => ({ ...(await original<object>()), listModelVersions: vi.fn() }));
vi.mock("../OntologyVersionView", () => ({ default: () => termView() }));
vi.mock("../../../api/http/httpClient", async (original) => ({
  ...(await original<object>()),
  requestJson: () => new Promise(() => undefined),
}));

const TERM = "https://example.invalid/fictional#Letter";
const LABEL = "http://www.w3.org/2000/01/rdf-schema#label";
const OWN: OntologyModule = {
  reference: "own@1",
  itemId: "own",
  name: "Fictional draft",
  graph: "model",
  core: false,
  library: null,
  release: null,
  upstream: null,
  missingImports: [],
  header: null,
};
const DETAILS: TermDetails = {
  version: "content@1",
  term: {
    iri: TERM,
    kind: "class",
    labels: [{ text: "Letter", language: "en" }],
    definitions: [],
    parents: [],
    domain: [],
    range: [],
    module: "own@1",
    deprecated: false,
    replacedBy: [],
  },
  declaredIn: ["own@1"],
  labels: [{ predicate: LABEL, text: "Letter", language: "en", datatype: null, modules: ["own@1"] }],
  definitions: [],
  children: [],
  restrictions: [],
  turtle: "",
  usage: [],
};
const PROJECTS = {
  projects: { status: "loaded", value: [] },
  selectedProjectId: "fictional",
  selectedProject: {
    status: "loaded",
    value: {
      project: { projectId: "fictional", name: "Fictional", installationOwned: false, basis: null },
      decisions: allowing(["propose_change"], "fictional"),
    },
  },
  mayChoose: () => true,
  reloadProjects: () => undefined,
  refreshSelectedProject: () => undefined,
} as const satisfies ProjectContextValue;

/** The one term with its details, as its own card shows it. */
function termView() {
  const lookup = { entitiesByIri: new Map(), entityTypeByIri: new Map(), onSelectRelatedEntity: () => undefined };
  return createElement(TermDetailsView, {
    projectId: "fictional",
    details: DETAILS,
    canPropose: true,
    knownIris: [TERM],
    modules: [OWN],
    lookup,
    editStep: "beforeThread",
  });
}

async function show(view: ReactNode) {
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(MemoryRouter, null, createElement(ProjectContext.Provider, { value: PROJECTS }, view)),
      ),
    );
    await Promise.resolve();
  });
}

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await show(termView());
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  vi.clearAllMocks();
});

/** The triples the first proposal adds, as its one patch. */
const firstAdded = () => {
  const edit = vi.mocked(proposeItemEdits).mock.calls[0]?.[2][0];
  return edit?.operation === "patch_rdf" ? edit.add_turtle : undefined;
};
const byLabel = (label: string) => container.querySelector<HTMLElement>(`[aria-label="${label}"]`);
const buttonNamed = (text: string) =>
  [...container.querySelectorAll("button")].find((found) => found.textContent === text);
const press = async (element: HTMLElement | null | undefined) => {
  expect(element).toBeTruthy();
  await act(async () => {
    element?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await Promise.resolve();
  });
};
const typeInto = async (field: HTMLElement | null, text: string) => {
  expect(field).toBeTruthy();
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, text);
    field?.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
};
/** Rename the label in place, then add a second one, each kept with Done. */
const editTwice = async () => {
  await press(byLabel(i18n.t("editing.edit", { text: i18n.t("ontologyViewer.proposals.labelText") })));
  await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Charter");
  await press(buttonNamed(i18n.t("editing.keep")));
  await press(buttonNamed(i18n.t("ontologyViewer.proposals.addLabel")));
  await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Urkunde");
  await typeInto(byLabel(i18n.t("ontologyViewer.proposals.language")), "de");
  await press(buttonNamed(i18n.t("editing.keep")));
};

describe("a term's labels edited in place, then one Save or Discard (F96)", () => {
  it("keep each edit unsaved, shown beside the old text, until Save", async () => {
    await editTwice();
    expect(container.querySelector("del")?.textContent).toContain("Letter");
    expect([...container.querySelectorAll("ins")].map((ins) => ins.textContent)).toEqual([
      expect.stringContaining("Charter"),
      expect.stringContaining("Urkunde"),
    ]);
    expect(container.textContent).toContain(i18n.t("editing.unsaved", { count: 2 }));
    expect(proposeItemEdits).not.toHaveBeenCalled();
    expect(startEdit).not.toHaveBeenCalled();
  });

  it("propose all edits by one Save, as one patch of the module that holds them, answering the edit step of the Thread the Save starts (ADR-0031 D2)", async () => {
    await editTwice();
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.propose")));
    expect(proposeItemEdits).toHaveBeenCalledTimes(1);
    expect(vi.mocked(proposeItemEdits).mock.calls[0]?.[2]).toEqual([
      {
        operation: "patch_rdf",
        kind: "ontology_module",
        item_id: "own",
        based_on: "1",
        add_turtle: `<${TERM}> <${LABEL}> "Charter"@en .\n<${TERM}> <${LABEL}> "Urkunde"@de .\n`,
        remove_turtle: `<${TERM}> <${LABEL}> "Letter"@en .\n`,
      },
    ]);
    // The edit names the term in the module version its edits go into.
    expect(startEdit).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({
        projectId: "fictional",
        workflow: "edit@1",
        contentVersion: "project@1",
        item: `own@1#${TERM}`,
      }),
    );
    expect(answerHumanStep).toHaveBeenCalledExactlyOnceWith(
      "edit-thread",
      expect.objectContaining({
        answersEntry: 2,
        result: expect.objectContaining({ change_set_id: "fictional-change-set", head: "head-1" }) as unknown,
      }),
    );
    expect(container.textContent).not.toContain(i18n.t("editing.unsaved", { count: 2 }));
    expect(container.querySelector('a[href="/threads/edit-thread"]')?.textContent).toBe(
      i18n.t("authoring.changeSet.openThread"),
    );
    // close an open edit once Save proposed it, so Cancel can't bring back the edit before it (Sol R1).
    {
      const editLabel = () => byLabel(i18n.t("editing.edit", { text: i18n.t("ontologyViewer.proposals.labelText") }));
      await press(editLabel());
      await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Charter");
      await press(buttonNamed(i18n.t("editing.keep")));
      await press(editLabel());
      await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Deed");
      await press(buttonNamed(i18n.t("ontologyViewer.proposals.propose")));
      expect(buttonNamed(i18n.t("common.cancel"))).toBeUndefined();
      expect(container.querySelector("ins")).toBeNull();
    }
  });

  it("keep what is being typed when another edit opens, so Save and the leave guard see it (Sol S1)", async () => {
    await press(byLabel(i18n.t("editing.edit", { text: i18n.t("ontologyViewer.proposals.labelText") })));
    await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Charter");
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.addLabel")));
    expect(container.textContent).toContain(i18n.t("editing.unsaved", { count: 1 }));
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.propose")));
    expect(firstAdded()).toBe(`<${TERM}> <${LABEL}> "Charter"@en .\n`);
  });

  it("open a new change set, in a Thread of its own, for the next edits, since the shown version doesn't hold the proposed ones (Sol S2)", async () => {
    const rename = async (text: string) => {
      await press(byLabel(i18n.t("editing.edit", { text: i18n.t("ontologyViewer.proposals.labelText") })));
      await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), text);
      await press(buttonNamed(i18n.t("editing.keep")));
      await press(buttonNamed(i18n.t("ontologyViewer.proposals.propose")));
    };
    await rename("Charter");
    await rename("Deed");
    expect(proposeItemEdits).toHaveBeenCalledTimes(2);
    expect(commitItemEdits).not.toHaveBeenCalled();
    const [first, second] = vi.mocked(startEdit).mock.calls.map(([start]) => start.requestKey);
    expect(first).not.toBe(second);
  });

  it("hold back Save while a new label's language is no language tag, saying why (Sol N2)", async () => {
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.addLabel")));
    await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Urkunde");
    await typeInto(byLabel(i18n.t("ontologyViewer.proposals.language")), "en_");
    expect(container.textContent).toContain(i18n.t("ontologyViewer.proposals.problems.language"));
    expect(buttonNamed(i18n.t("ontologyViewer.proposals.propose"))?.disabled).toBe(true);
  });

  it("restore a new label's language with its text on Cancel (Sol N3)", async () => {
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.addLabel")));
    await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Urkunde");
    await typeInto(byLabel(i18n.t("ontologyViewer.proposals.language")), "de");
    await press(buttonNamed(i18n.t("editing.keep")));
    const editAdded = [
      ...container.querySelectorAll<HTMLElement>(
        `[aria-label="${i18n.t("editing.edit", { text: i18n.t("ontologyViewer.proposals.labelText") })}"]`,
      ),
    ].at(-1);
    await press(editAdded);
    await typeInto(byLabel(i18n.t("ontologyViewer.proposals.language")), "fr");
    await press(buttonNamed(i18n.t("common.cancel")));
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.propose")));
    expect(firstAdded()).toBe(`<${TERM}> <${LABEL}> "Urkunde"@de .\n`);
  });

  it("drop every edit on Discard, sending nothing", async () => {
    await editTwice();
    await press(buttonNamed(i18n.t("editing.discard")));
    expect(container.querySelector("ins")).toBeNull();
    expect(container.textContent).toContain("Letter");
    expect(container.textContent).not.toContain(i18n.t("editing.unsaved", { count: 2 }));
    expect(proposeItemEdits).not.toHaveBeenCalled();
    // close the field being typed in on Discard, so Cancel can't bring an edit back (Sol N1).
    {
      const editLabel = () => byLabel(i18n.t("editing.edit", { text: i18n.t("ontologyViewer.proposals.labelText") }));
      await press(editLabel());
      await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Charter");
      await press(buttonNamed(i18n.t("editing.keep")));
      await press(editLabel());
      await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Deed");
      await press(buttonNamed(i18n.t("editing.discard")));
      expect(byLabel(i18n.t("ontologyViewer.proposals.labelText"))).toBeNull();
      expect(buttonNamed(i18n.t("common.cancel"))).toBeUndefined();
      expect(container.querySelector("ins")).toBeNull();
    }
  });
});

// Spec: lost unsaved work is a defect. The page reads its versions again every minute, asked for by nobody: when that
// reading fails, the edits not yet saved stay.
it("keeps a term's unsaved label edit when the page's look for newer versions fails", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  try {
    const version = { reference: `fictional@${"a".repeat(40)}`, commit: "a".repeat(40), message: "First" };
    vi.mocked(listModelVersions)
      .mockResolvedValueOnce([version as ContentVersion])
      .mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
    const terms = createElement(Route, { index: true, element: createElement(TermsPage) });
    await show(
      createElement(Routes, null, createElement(Route, { path: "/", element: createElement(OntologyPage) }, terms)),
    );
    await editTwice();
    await act(() => vi.advanceTimersByTimeAsync(60_000));
    expect(listModelVersions).toHaveBeenCalledTimes(2);
    expect(container.querySelector("ins")?.textContent).toContain("Charter");
    expect(container.textContent).toContain(i18n.t("editing.unsaved", { count: 2 }));
  } finally {
    vi.useRealTimers();
  }
});
