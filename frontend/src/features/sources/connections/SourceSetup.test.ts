// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import * as hosting from "../../../api/content/hostingApi";
import SourceSetup from "./SourceSetup";

const fixture = vi.hoisted(() => ({ sources: [] as { id: string; name: string }[], workspace: null as hosting.Workspace | null }));
vi.mock("../../../api/content/hostingApi", () => ({
  listHostedSources: vi.fn(() => Promise.resolve(fixture.sources)),
  readProjectWorkspace: vi.fn(() => Promise.resolve(fixture.workspace)),
  createHostedSource: vi.fn((_project: string, name: string) => {
    const source = { id: "source", name }; fixture.sources = [source]; return Promise.resolve(source);
  }),
  createProjectWorkspace: vi.fn(() => { fixture.workspace = { id: "workspace", mounts: [] }; return Promise.resolve(fixture.workspace); }),
  configureSourceMirror: vi.fn(() => Promise.resolve()),
  fetchSourceMirror: vi.fn(() => Promise.resolve("fetched")),
  mountHostedSource: vi.fn(() => Promise.resolve({ id: "workspace", mounts: [] })),
  createSourceConnection: vi.fn(() => Promise.resolve()),
}));
vi.mock("../../../api/content/workflowsApi", () => ({ listWorkflows: vi.fn(() => Promise.resolve({ version: "model@v", workflows: [{ reference: "workflow@pinned", name: "Update fictional source" }] })) }));
let host: HTMLDivElement;
let root: Root;

async function render(mayChange = true, mayManage = true) {
  await act(async () => { await Promise.resolve(); root.render(createElement(SourceSetup, {
    projectId: "project", mayChange, mayManage, corpora: [{ corpusId: "corpus", name: "Fictional register", latestVersion: { collectionId: "corpus", commit: "v" }, segmentation: {} }], onChanged: vi.fn(),
  })); });
}
async function control(label: string, value: string) {
  // A field's label names its control by `htmlFor` (ui/forms/Field), as a screen reader finds it.
  const field = [...host.querySelectorAll("label")].find((element) => element.textContent === label);
  const input = field === undefined ? null : host.ownerDocument.getElementById(field.htmlFor);
  if (!(input instanceof HTMLInputElement || input instanceof HTMLSelectElement || input instanceof HTMLTextAreaElement)) throw new Error(`Missing ${label}`);
  await act(async () => { await Promise.resolve();
    Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input), "value")?.set?.call(input, value);
    input.dispatchEvent(new Event(input instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
  });
}
async function click(label: string) {
  const button = [...host.querySelectorAll("button")].find((element) => element.textContent === label);
  if (!button) throw new Error(`Missing ${label}`);
  await act(async () => { await Promise.resolve(); button.click(); });
}
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  fixture.sources = []; fixture.workspace = null; vi.clearAllMocks();
  await i18n.changeLanguage("en");
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); });

it("creates the workspace, source, mirror, selected mount and pinned workflow connection through the forms", async () => {
  // Spec: M3-9-C1 replaces the rehearsal's setup API fallback with the existing Sources UI.
  await render();
  expect(host.textContent).toContain("This project has no workspace yet.");
  expect(hosting.createProjectWorkspace).not.toHaveBeenCalled();
  await click("Create workspace");
  expect(hosting.createProjectWorkspace).toHaveBeenCalledExactlyOnceWith("project");
  await control("Source name", "Fictional register"); await click("Create source");
  expect(hosting.createHostedSource).toHaveBeenCalledExactlyOnceWith("project", "Fictional register");
  await control("Public upstream URL", "https://example.invalid/fiction.git");
  await click("Save mirror for this branch only");
  expect(hosting.configureSourceMirror).toHaveBeenCalledExactlyOnceWith("source", "https://example.invalid/fiction.git", "main", null);
  expect(hosting.fetchSourceMirror).not.toHaveBeenCalled();
  await click("Fetch saved mirror");
  expect(host.textContent).toContain("Source fetched.");
  await control("Mount name", "fiction"); await control("Shared workspace paths (one per line)", "rg_json\nnotes");
  await click("Mount source");
  expect(hosting.mountHostedSource).toHaveBeenCalledExactlyOnceWith("workspace", { sourceId: "source", name: "fiction", policy: "automatic", selection: ["rg_json", "notes"] });
  await control("Update workflow", "workflow@pinned"); await click("Create connection");
  expect(hosting.createSourceConnection).toHaveBeenCalledExactlyOnceWith("source", { corpusId: "corpus", branch: "main", policy: "automatic", workflow: "workflow@pinned" });
  expect(host.textContent).toContain("Connection created.");
});

it("shows workspace reads but no setup writes to a reader", async () => {
  // Spec: the existing hosting routes reserve source management for manage_curators.
  await render(false, false);
  expect(host.textContent).toContain("Project workspace");
  expect(host.querySelectorAll("button")).toHaveLength(0);
  expect(host.querySelectorAll("form")).toHaveLength(0);
});
