// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { commitPatches, proposeChangeSet } from "../../../api/content/changeSetsApi";
import type { OntologyModule, TermDetails } from "../../../api/content/ontologyApi";
import i18n from "../../../i18n";
import { ProjectContext, type ProjectContextValue } from "../../../projects/projectContext";
import { TermDetailsView } from "./TermDetailCard";

vi.mock("../../../shell/workspace", () => ({ useWorkspace: () => ({ split: { isOpen: true, open: vi.fn() } }) }));
vi.mock("../../changeSets/ChangeSetPicker", () => ({ default: () => null }));
vi.mock("../../discussion/DiscussionPanel", () => ({ default: () => null }));
vi.mock("../../../api/content/changeSetsApi", () => ({
  proposeChangeSet: vi.fn(() => Promise.resolve({ kind: "proposed", changeSetId: "fictional-change-set" })),
  commitPatches: vi.fn(),
  readChangeSetHead: vi.fn(),
}));

const TERM = "https://example.invalid/fictional#Letter";
const LABEL = "http://www.w3.org/2000/01/rdf-schema#label";
const OWN: OntologyModule = { reference: "own@1", itemId: "own", name: "Fictional draft", graph: "model", core: false, library: null };
const DETAILS: TermDetails = {
  version: "content@1",
  term: { iri: TERM, kind: "class", labels: [{ text: "Letter", language: "en" }], definition: null, parents: [], domain: [], range: [], module: "own@1" },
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
    value: { project: { projectId: "fictional", name: "Fictional", installationOwned: false, basis: null }, permittedActions: new Set(["propose_change"]) },
  },
  selectProject: () => undefined,
  mayChoose: () => true,
  reloadProjects: () => undefined,
  refreshSelectedProject: () => undefined,
} as const satisfies ProjectContextValue;

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  const lookup = { entitiesByIri: new Map(), entityTypeByIri: new Map(), onSelectRelatedEntity: () => undefined };
  const view = createElement(TermDetailsView, { projectId: "fictional", details: DETAILS, canPropose: true, knownIris: [TERM], modules: [OWN], lookup });
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(ProjectContext.Provider, { value: PROJECTS }, view)));
    await Promise.resolve();
  });
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
  vi.clearAllMocks();
});

const byLabel = (label: string) => container.querySelector<HTMLElement>(`[aria-label="${label}"]`);
const buttonNamed = (text: string) => [...container.querySelectorAll("button")].find((found) => found.textContent === text);
const press = async (element: HTMLElement | null | undefined) => {
  expect(element).toBeTruthy();
  await act(async () => { element?.dispatchEvent(new MouseEvent("click", { bubbles: true })); await Promise.resolve(); });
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
    expect([...container.querySelectorAll("ins")].map((ins) => ins.textContent)).toEqual([expect.stringContaining("Charter"), expect.stringContaining("Urkunde")]);
    expect(container.textContent).toContain(i18n.t("editing.unsaved", { count: 2 }));
    expect(proposeChangeSet).not.toHaveBeenCalled();
  });

  it("propose all edits by one Save, as one patch of the module that holds them", async () => {
    await editTwice();
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.propose")));
    expect(proposeChangeSet).toHaveBeenCalledTimes(1);
    expect(vi.mocked(proposeChangeSet).mock.calls[0]?.[2]).toEqual([
      {
        itemId: "own",
        basedOn: "1",
        addTurtle: `<${TERM}> <${LABEL}> "Charter"@en .\n<${TERM}> <${LABEL}> "Urkunde"@de .\n`,
        removeTurtle: `<${TERM}> <${LABEL}> "Letter"@en .\n`,
      },
    ]);
    expect(container.textContent).not.toContain(i18n.t("editing.unsaved", { count: 2 }));
    expect(container.textContent).toContain(i18n.t("ontologyViewer.proposals.sentTitle"));
  });

  it("keep what is being typed when another edit opens, so Save and the leave guard see it (Sol S1)", async () => {
    await press(byLabel(i18n.t("editing.edit", { text: i18n.t("ontologyViewer.proposals.labelText") })));
    await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Charter");
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.addLabel")));
    expect(container.textContent).toContain(i18n.t("editing.unsaved", { count: 1 }));
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.propose")));
    expect(vi.mocked(proposeChangeSet).mock.calls[0]?.[2][0]?.addTurtle).toBe(`<${TERM}> <${LABEL}> "Charter"@en .\n`);
  });

  it("open a new change set again for the next edits, since the shown version doesn't hold the proposed ones (Sol S2)", async () => {
    const rename = async (text: string) => {
      await press(byLabel(i18n.t("editing.edit", { text: i18n.t("ontologyViewer.proposals.labelText") })));
      await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), text);
      await press(buttonNamed(i18n.t("editing.keep")));
      await press(buttonNamed(i18n.t("ontologyViewer.proposals.propose")));
    };
    await rename("Charter");
    await rename("Deed");
    expect(proposeChangeSet).toHaveBeenCalledTimes(2);
    expect(commitPatches).not.toHaveBeenCalled();
  });

  it("close the field being typed in on Discard, so Cancel can't bring an edit back (Sol N1)", async () => {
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
    const editAdded = [...container.querySelectorAll<HTMLElement>(`[aria-label="${i18n.t("editing.edit", { text: i18n.t("ontologyViewer.proposals.labelText") })}"]`)].at(-1);
    await press(editAdded);
    await typeInto(byLabel(i18n.t("ontologyViewer.proposals.language")), "fr");
    await press(buttonNamed(i18n.t("common.cancel")));
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.propose")));
    expect(vi.mocked(proposeChangeSet).mock.calls[0]?.[2][0]?.addTurtle).toBe(`<${TERM}> <${LABEL}> "Urkunde"@de .\n`);
  });

  it("close an open edit once Save proposed it, so Cancel can't bring back the edit before it (Sol R1)", async () => {
    const editLabel = () => byLabel(i18n.t("editing.edit", { text: i18n.t("ontologyViewer.proposals.labelText") }));
    await press(editLabel());
    await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Charter");
    await press(buttonNamed(i18n.t("editing.keep")));
    await press(editLabel());
    await typeInto(byLabel(i18n.t("ontologyViewer.proposals.labelText")), "Deed");
    await press(buttonNamed(i18n.t("ontologyViewer.proposals.propose")));
    expect(buttonNamed(i18n.t("common.cancel"))).toBeUndefined();
    expect(container.querySelector("ins")).toBeNull();
  });

  it("drop every edit on Discard, sending nothing", async () => {
    await editTwice();
    await press(buttonNamed(i18n.t("editing.discard")));
    expect(container.querySelector("ins")).toBeNull();
    expect(container.textContent).toContain("Letter");
    expect(container.textContent).not.toContain(i18n.t("editing.unsaved", { count: 2 }));
    expect(proposeChangeSet).not.toHaveBeenCalled();
  });
});
