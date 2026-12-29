// @vitest-environment happy-dom
// Spec: content.md D-8 ("an imported module must be added as an item"), IM-RULES P-B ("actions, not dead displays.
// Something unavailable says why, and where it can be done") and IM-DATA-MODEL, 15 Nov 20:17 (it works "or DMW says
// plainly that it does not"); design note of 22 Dec, slice A. On the newest version the warning offers the import Run
// for each module, as the server lets the person start it, says why when the Run can't take a file to pin, and tells a
// project that follows no repository that the first one cannot be added here yet. Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { unlisted, type Decision } from "../../../api/access/decisions";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import type { WorkflowInputSummary, WorkflowSummary } from "../../../api/content/workflowsApi";
import { toUiError } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import MissingImports from "./MissingImports";
import type { ImportRun } from "./useImportRun";

const ALLOWED: Decision = { refusal: null, concern: null, remedy: null, projectId: "harbours" };
const LACKS_PERMISSION: Decision = {
  refusal: "missing_permission",
  concern: "viewer",
  remedy: { needs: "propose_change", holders: [], deciders: ["Ada Fictional"], canRequest: true },
  projectId: "harbours",
};

function input(name: string): WorkflowInputSummary {
  return { name, destination: `import.${name}`, label: name, accepts: [], required: false, binding: null };
}

/** The import Workflow as a library lists it; before its files to pin it took only the version and a skill folder. */
function workflow(inputs: readonly string[]): WorkflowSummary {
  const listed: Partial<WorkflowSummary> = { reference: "import@3", inputs: inputs.map(input) };
  return listed as WorkflowSummary;
}

const TAKES_FILES = workflow(["version", "folder", "add", "retire"]);

const prepared: [string, Readonly<Record<string, string>>][] = [];

const still = () => undefined;
function importRun(read: ImportRun["shipped"]["state"], starting: Decision = ALLOWED): ImportRun {
  return {
    shipped: { state: read, reload: still, refresh: still, poll: still, failure: null, settled: true },
    workflow: read.status === "loaded" ? read.value.workflow : undefined,
    starting,
    prepare: (contentVersion, inputValues) => prepared.push([contentVersion, inputValues]),
  };
}

function loaded(found: WorkflowSummary | null): ImportRun["shipped"]["state"] {
  return { status: "loaded", value: { workflow: found, contentVersion: "harbours@abc" } };
}

function module(name: string, missingImports: readonly string[]): OntologyModule {
  return {
    reference: `${name}@1`,
    itemId: name,
    name,
    graph: "model",
    core: false,
    library: null,
    release: null,
    upstream: null,
    missingImports,
    header: null,
  };
}

/** A module of the DMW basis a project inherits: its imports are its library's to hold. */
const INHERITED: OntologyModule = {
  ...module("DMW terms", ["http://www.w3.org/ns/prov-o#"]),
  library: { projectId: "fictional-library", version: "1" },
};

const MODULES = [module("harbour.ttl", ["https://example.org/fictional/places"]), module("ships.ttl", [])];

beforeAll(async () => {
  await i18n.changeLanguage("en");
});

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
  prepared.length = 0;
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

function rendered(
  run: ImportRun,
  newest: string | null = "harbours@abc",
  followsRepository = true,
  modules: readonly OntologyModule[] = MODULES,
): void {
  const props = { modules, importRun: run, newest, followsRepository };
  act(() => {
    root.render(withWorkspace(createElement(MemoryRouter, null, createElement(MissingImports, props))));
  });
}

function addButtons(): HTMLButtonElement[] {
  return [...container.querySelectorAll("button")].filter((button) => button.textContent === "Add as a module …");
}

/** What the button says to a screen reader beside its name: why it can't act. */
function describedReason(button: HTMLButtonElement | undefined): string | undefined {
  const described = button?.getAttribute("aria-describedby");
  return [...container.querySelectorAll("[id]")].find((element) => element.id === described)?.textContent;
}

function pressed(button: HTMLButtonElement | undefined): void {
  act(() => {
    button?.click();
  });
}

it("offers each module that misses an import the import Run at the newest version, the IRI beside it", () => {
  rendered(importRun(loaded(TAKES_FILES)));

  const buttons = addButtons();
  expect(buttons).toHaveLength(1);
  expect(buttons[0]?.getAttribute("aria-label")).toBe("Add as a module, an import of harbour.ttl");
  expect(buttons[0]?.closest("li")?.textContent).toContain("https://example.org/fictional/places");
  expect(container.textContent).toContain("must be in a repository this project already follows");

  pressed(buttons[0]);

  expect(prepared).toEqual([["harbours@abc", {}]]);
});

it("tells a project that follows no repository that it cannot add one here yet, and offers no Run", () => {
  rendered(importRun(loaded(TAKES_FILES)), "harbours@abc", false);

  expect(addButtons()).toHaveLength(0);
  expect(container.textContent).toContain("https://example.org/fictional/places");
  expect(container.textContent).toContain(
    "This project follows no repository yet, and adding the first one is not possible on this page yet.",
  );
});

it("offers nothing to add on an older version, which takes no additions", () => {
  rendered(importRun(loaded(TAKES_FILES)), null);

  expect(addButtons()).toHaveLength(0);
  expect(container.textContent).toContain("https://example.org/fictional/places");
  expect(container.textContent).not.toContain("already follows");
  expect(container.textContent).not.toContain("follows no repository");
});

it("shows a person who lacks the permission the locked button with what they need, and starts nothing", () => {
  rendered(importRun(loaded(TAKES_FILES), LACKS_PERMISSION));

  const button = addButtons()[0];
  expect(button?.getAttribute("aria-disabled")).toBe("true");
  expect(describedReason(button)).toContain("You need");
  pressed(button);

  expect(button?.getAttribute("aria-expanded")).toBe("true");
  expect(prepared).toEqual([]);
});

it("offers no button while the server's decision is not known yet", () => {
  rendered(importRun(loaded(TAKES_FILES), unlisted("harbours")));

  expect(addButtons()).toHaveLength(0);
  expect(container.textContent).toContain("https://example.org/fictional/places");
});

it.each([
  ["the library ships no import Workflow", loaded(null), "predates the import process schema"],
  ["its import Workflow takes no files to pin", loaded(workflow(["version", "folder"])), "predates pinning new files"],
  ["the Workflow is still being read", { status: "loading" } as const, "Reading the project's import process schema"],
  [
    "the Workflow could not be read",
    { status: "failed", error: toUiError(new Error("offline")) } as const,
    "Try again beside “Check for a new version”",
  ],
])("says why the button does nothing where %s", (_case, read, reason) => {
  rendered(importRun(read));

  const button = addButtons()[0];
  expect(button?.getAttribute("aria-disabled")).toBe("true");
  pressed(button);

  expect(prepared).toEqual([]);
  expect(describedReason(button)).toContain(reason);
});

it("offers the step on the project's own modules only, never on a module a pinned library holds", () => {
  rendered(importRun(loaded(TAKES_FILES)), "harbours@abc", true, [...MODULES, INHERITED]);

  expect(addButtons().map((button) => button.getAttribute("aria-label"))).toEqual([
    "Add as a module, an import of harbour.ttl",
  ]);
  expect(container.textContent).toContain("http://www.w3.org/ns/prov-o#");
});

it.each([
  ["follows a repository", true],
  ["follows none", false],
])("only lists an inherited module's imports, offering nothing, in a project that %s", (_case, follows) => {
  rendered(importRun(loaded(TAKES_FILES)), "harbours@abc", follows, [INHERITED]);

  expect(addButtons()).toHaveLength(0);
  expect(container.textContent).toContain("http://www.w3.org/ns/prov-o#");
  expect(container.textContent).not.toContain("already follows");
  expect(container.textContent).not.toContain("follows no repository");
});

it("is not shown while every import is held", () => {
  const props = { modules: [module("ships.ttl", [])], importRun: importRun(loaded(TAKES_FILES)) };
  act(() => {
    root.render(createElement(MissingImports, { ...props, newest: "harbours@abc", followsRepository: true }));
  });

  expect(container.textContent).toBe("");
});
