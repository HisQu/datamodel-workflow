// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessRefusal, Decision } from "../../../../api/access/decisions";
import type { ProjectSummary } from "../../../../api/projectsApi";
import { startThread } from "../../../../api/threads/threadsApi";
import { UiErrorException } from "../../../../errors/uiError";
import { ProjectContext, ProjectListContext, type ProjectContextValue, type ProjectListValue } from "../../../../projects/projectContext";
import { withWorkspace } from "../../../../shell/workspace/workspaceTestFixture";
import AuthorPreparation from "./AuthorPreparation";

/**
 * Spec: IM-PROJECTS (Johannes, 24 Nov: "lift the permission blockers for actual users wanting to create processes";
 * DMW items are not changed, new items are made from them) and GS-8: New step in DMW's own project never leads
 * to a Start that cannot work. It says the project is read-only, offers by name the projects the person may write
 * to, and starts the same step there; a missing grant says what is missing. Fictional data only.
 */

const prepare = vi.hoisted(() => vi.fn());
vi.mock("react-i18next", async () => {
  const { createElement: element } = await import("react");
  return {
    useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
    Trans: ({ i18nKey }: { i18nKey: string }) => element("span", null, i18nKey),
  };
});
vi.mock("../useThreadPreparation", () => ({ useThreadPreparation: () => ({ prepare }) }));
vi.mock("../../../../api/content/workflowsApi", () => ({ listWorkflows: vi.fn().mockResolvedValue({ version: "project@model", workflows: [] }), listWorkflowsGiving: vi.fn() }));
vi.mock("../../../../api/content/processTermWords", async (original) => ({ ...await original(), requireProcessTerms: vi.fn().mockResolvedValue(undefined), itemKindClass: () => null }));
vi.mock("../../../../api/threads/threadsApi", () => ({ newClientKey: () => "fresh-key", startThread: vi.fn(), postMessage: vi.fn().mockResolvedValue({}) }));
vi.mock("../../data/threadListEvents", () => ({ notifyThreadListChanged: vi.fn() }));

const CORE: ProjectSummary = { projectId: "dmw", name: "DMW", installationOwned: true, basis: null };
const WORKSHOP: ProjectSummary = { projectId: "workshop", name: "Fictional workshop", installationOwned: false, basis: null };
const READING: ProjectSummary = { projectId: "reading", name: "Fictional reading room", installationOwned: false, basis: null };
/** A project whose access ended after the list was read: its overview is refused. */
const GONE: ProjectSummary = { projectId: "gone", name: "Fictional closed archive", installationOwned: false, basis: null };

const allowed = (projectId: string): Decision<AccessRefusal> => ({ refusal: null, concern: null, remedy: null, projectId });
const coreRefusal: Decision<AccessRefusal> = { refusal: "dmw_core", concern: "state", remedy: null, projectId: CORE.projectId };
const readerRefusal: Decision<AccessRefusal> = { refusal: "missing_permission", concern: "viewer", remedy: { needs: "propose", holders: [], deciders: [], canRequest: false }, projectId: READING.projectId };
/** What each project lets this person do, as Accounts serves it: an installation administrator, a reader of one project. */
const PROPOSE: Record<string, Decision<AccessRefusal>> = { dmw: coreRefusal, workshop: allowed("workshop"), reading: readerRefusal };

const author = (projectId: string) => ({ kind: "author", projectId, returnTo: null, itemKind: "step", draft: null, name: "" }) as const;

function projectList(projects: readonly ProjectSummary[]): ProjectListValue {
  return {
    projects: { status: "loaded", value: projects },
    projectRefused: () => undefined,
    readOverview: (projectId) => projectId === GONE.projectId ? Promise.reject(new Error("refused")) : Promise.resolve({ project: projects.find((project) => project.projectId === projectId) ?? CORE, decisions: new Map([["propose_change", PROPOSE[projectId] ?? readerRefusal]]) }),
    mayChoose: () => true,
    reloadProjects: () => undefined,
    decisionsRevision: () => 0,
    decisionsChanged: () => undefined,
  };
}

/** A tab in `project`, as `ProjectScopeProvider` gives it, with its served decision on proposing changes. */
function tabIn(project: ProjectSummary, projects: readonly ProjectSummary[], children: ReactNode): ReactNode {
  const value: ProjectContextValue = {
    projects: { status: "loaded", value: projects },
    selectedProjectId: project.projectId,
    selectedProject: { status: "loaded", value: { project, decisions: new Map([["propose_change", PROPOSE[project.projectId] ?? readerRefusal]]) } },
    mayChoose: () => true,
    reloadProjects: () => undefined,
    refreshSelectedProject: () => undefined,
  };
  return createElement(ProjectContext.Provider, { value }, children);
}

const preparationIn = (project: ProjectSummary, projects: readonly ProjectSummary[], intentProject = project.projectId) =>
  tabIn(project, projects, createElement(AuthorPreparation, { intent: author(intentProject), requestKey: `request-${project.projectId}`, onStarted: () => undefined }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  prepare.mockClear();
  vi.mocked(startThread).mockReset();
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  vi.unstubAllGlobals();
});

async function show(projects: readonly ProjectSummary[], ...tabs: ReactNode[]) {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, withWorkspace(createElement(ProjectListContext.Provider, { value: projectList(projects) }, ...tabs))));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

const buttons = (label: string) => [...host.querySelectorAll("button")].filter((candidate) => candidate.textContent.includes(label));
const settle = () => act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });

it("in DMW's own project, says it is read-only and offers by name only the projects the administrator may write to", async () => {
  const projects = [CORE, GONE, WORKSHOP, READING];
  await show(projects, preparationIn(CORE, projects));
  expect(host.textContent).toContain("refusals.dmw_core");
  expect(host.textContent).toContain("Fictional workshop");
  expect(host.textContent).not.toContain("Fictional reading room");
  expect(host.textContent).not.toContain("Fictional closed archive");
  expect(buttons("threads.prepare.run.start")).toHaveLength(0);
  await act(async () => { buttons("Fictional workshop")[0]?.click(); await Promise.resolve(); });
  expect(prepare).toHaveBeenCalledExactlyOnceWith({ ...author(WORKSHOP.projectId), message: "authoring.ask.newItem" }, { inPlace: true });
  expect(startThread).not.toHaveBeenCalled();
});

it("starts the same new step in the project chosen instead, never in DMW's own", async () => {
  vi.mocked(startThread).mockResolvedValue({ threadId: "thread-1" } as Awaited<ReturnType<typeof startThread>>);
  const projects = [CORE, WORKSHOP];
  await show(projects, preparationIn(WORKSHOP, projects));
  await act(async () => { buttons("threads.prepare.run.start")[0]?.click(); await Promise.resolve(); });
  await settle();
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ projectId: WORKSHOP.projectId }));
});

it("shows a reader the grant they lack instead of Start", async () => {
  const projects = [CORE, READING];
  await show(projects, preparationIn(READING, projects));
  expect(host.textContent).toContain("refusals.blocked.need");
  expect(buttons("threads.prepare.run.start")).toHaveLength(0);
});

it("in DMW's own project with no project to write to, points to the projects list and offers no Start", async () => {
  const projects = [CORE, READING];
  await show(projects, preparationIn(CORE, projects));
  expect(host.textContent).toContain("threads.start.coreReadOnly");
  expect(host.textContent).not.toContain("Fictional reading room");
  expect(buttons("threads.prepare.run.start")).toHaveLength(0);
});

it("turns the server's DMW-core refusal of a direct address or a stale tab into the same choice, not a request for rights", async () => {
  const problem = { type: "urn:dmw:error:permission_denied", title: "", status: 403, instance: "/", code: "permission_denied", requestId: "fictional-request", detail: "", details: { refusal: "dmw_core", concern: "state", remedy: null, resource_kind: "project" } };
  vi.mocked(startThread).mockRejectedValue(new UiErrorException({ kind: "problem", problem }));
  const projects = [CORE, WORKSHOP];
  // The tab's decision was read before; the address names DMW's own project.
  await show(projects, preparationIn(WORKSHOP, projects, CORE.projectId));
  const textarea = host.querySelector("textarea");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(textarea, "My own request");
    textarea?.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => { buttons("threads.prepare.run.start")[0]?.click(); await Promise.resolve(); });
  await settle();
  expect(host.textContent).toContain("refusals.dmw_core");
  expect(host.textContent).not.toContain("errors.permission_denied");
  expect(buttons("threads.prepare.run.start")).toHaveLength(0);
  // The person's own message goes along; the refused preparation is replaced, not left open.
  await act(async () => { buttons("Fictional workshop")[0]?.click(); await Promise.resolve(); });
  expect(prepare).toHaveBeenCalledExactlyOnceWith({ ...author(WORKSHOP.projectId), message: "My own request" }, { inPlace: true });
});

it("follows each tab's own project: DMW's own offers the choice while a writable one offers Start", async () => {
  const projects = [CORE, WORKSHOP];
  await show(projects, preparationIn(CORE, projects), preparationIn(WORKSHOP, projects));
  expect(host.textContent).toContain("refusals.dmw_core");
  expect(buttons("threads.prepare.run.start")).toHaveLength(1);
});
