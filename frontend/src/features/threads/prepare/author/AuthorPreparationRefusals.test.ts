// @vitest-environment happy-dom
import { act, createElement, Fragment, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessRefusal, Decision } from "../../../../api/access/decisions";
import type { ProjectSummary } from "../../../../api/projectsApi";
import { startThread } from "../../../../api/threads/threadsApi";
import { UiErrorException } from "../../../../errors/uiError";
import { ProjectContext, type ProjectContextValue } from "../../../../projects/projectContext";
import { withWorkspace } from "../../../../shell/workspace/workspaceTestFixture";
import AuthorPreparation from "./AuthorPreparation";

/**
 * Spec: IM-PROJECTS (Johannes, 24 Nov: "lift the permission blockers for actual users wanting to create processes";
 * DMW items are not changed, new items are made from them) and GS-8: New step in DMW's own project never leads
 * to a Start that cannot work. It says the project is read-only, offers by name the projects the person may write
 * open, moves the same step there, where that project's own decision shows Start or what is missing. Fictional data only.
 */

const { prepare, creating } = vi.hoisted(() => {
  // Each test that reaches New project sets the installation's decision on making one.
  const decided: { decision: unknown } = { decision: null };
  return { prepare: vi.fn(), creating: decided };
});
vi.mock("react-i18next", async () => {
  const { createElement: element } = await import("react");
  return {
    useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
    Trans: ({ i18nKey }: { i18nKey: string }) => element("span", null, i18nKey),
  };
});
vi.mock("../useThreadPreparation", () => ({ useThreadPreparation: () => ({ prepare }) }));
// The installation's decision on making a project, as the session serves it.
vi.mock("../../../../session/sessionContext", () => ({ useSession: () => ({ session: {} }) }));
vi.mock("../../../../session/sessionMachine", () => ({ sessionDecision: () => creating.decision }));
// Every project here pins "Improve this process", which proposes steps: the agent's way.
vi.mock("../../../../api/content/workflowsApi", () => ({
  listWorkflows: vi.fn().mockResolvedValue({
    version: "project@model",
    workflows: [
      {
        reference: "improve@1",
        name: "Improve this process",
        description: "",
        stepCount: 5,
        readsSourceVersion: false,
        runsInProject: true,
        abstract: false,
        inputs: [],
        purpose: "change_process",
        library: null,
        fromBasis: false,
        partOf: [],
        kindClass: "https://w3id.org/hisqu/dmw/process#Workflow",
        generalWorkflows: [],
        theme: null,
        searchText: "",
      },
    ],
  }),
  listWorkflowsGiving: vi.fn().mockResolvedValue(new Set(["improve@1"])),
}));
vi.mock("../../../../api/content/processTermWords", async (original) => ({
  ...(await original()),
  requireProcessTerms: vi.fn().mockResolvedValue(undefined),
  itemKindClass: () => "https://w3id.org/hisqu/dmw/process#Step",
}));
vi.mock("../../../../api/threads/threadsApi", () => ({
  newClientKey: () => "fresh-key",
  startThread: vi.fn(),
  postMessage: vi.fn().mockResolvedValue({}),
}));
vi.mock("../../data/threadListEvents", () => ({ notifyThreadListChanged: vi.fn() }));
// The project chosen pins an older version of the DMW item than DMW's own project shows.
vi.mock("../../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  getItemVersionById: vi.fn().mockResolvedValue({ reference: "step-1@pinned" }),
}));

const CORE: ProjectSummary = { projectId: "dmw", name: "DMW", installationOwned: true, basis: null };
const WORKSHOP: ProjectSummary = {
  projectId: "workshop",
  name: "Fictional workshop",
  installationOwned: false,
  basis: null,
};
const READING: ProjectSummary = {
  projectId: "reading",
  name: "Fictional reading room",
  installationOwned: false,
  basis: null,
};

const allowed = (projectId: string): Decision<AccessRefusal> => ({
  refusal: null,
  concern: null,
  remedy: null,
  projectId,
});
const coreRefusal: Decision<AccessRefusal> = {
  refusal: "dmw_core",
  concern: "state",
  remedy: null,
  projectId: CORE.projectId,
};
const readerRefusal: Decision<AccessRefusal> = {
  refusal: "missing_permission",
  concern: "viewer",
  remedy: { needs: "propose", holders: [], deciders: [], canRequest: false },
  projectId: READING.projectId,
};
/** What each project lets this person do, as Accounts serves it: an installation administrator, a reader of one project. */
const PROPOSE: Record<string, Decision<AccessRefusal>> = {
  dmw: coreRefusal,
  workshop: allowed("workshop"),
  reading: readerRefusal,
};

const author = (projectId: string) =>
  ({ kind: "author", projectId, returnTo: null, itemKind: "step", draft: null, name: "" }) as const;

/** A tab in `project`, as `ProjectScopeProvider` gives it, with its served decision on proposing changes. */
function tabIn(project: ProjectSummary, projects: readonly ProjectSummary[], children: ReactNode): ReactNode {
  const value: ProjectContextValue = {
    projects: { status: "loaded", value: projects },
    selectedProjectId: project.projectId,
    selectedProject: {
      status: "loaded",
      value: { project, decisions: new Map([["propose_change", PROPOSE[project.projectId] ?? readerRefusal]]) },
    },
    mayChoose: () => true,
    reloadProjects: () => undefined,
    refreshSelectedProject: () => undefined,
  };
  return createElement(ProjectContext.Provider, { value }, children);
}

const preparationIn = (
  project: ProjectSummary,
  projects: readonly ProjectSummary[],
  intentProject = project.projectId,
) =>
  tabIn(
    project,
    projects,
    createElement(AuthorPreparation, {
      intent: author(intentProject),
      requestKey: `request-${project.projectId}`,
      onStarted: () => undefined,
    }),
  );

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
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});

async function show(...tabs: ReactNode[]) {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, withWorkspace(createElement(Fragment, null, ...tabs))));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

const buttons = (label: string) =>
  [...host.querySelectorAll("button")].filter((candidate) => candidate.textContent.includes(label));
const settle = () =>
  act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });

it("in DMW's own project, says it is read-only and offers the person's other projects by name, never DMW's own", async () => {
  const projects = [CORE, WORKSHOP, READING];
  await show(preparationIn(CORE, projects));
  expect(host.textContent).toContain("refusals.dmw_core");
  expect(buttons("Fictional workshop")).toHaveLength(1);
  expect(buttons("Fictional reading room")).toHaveLength(1);
  expect(buttons("DMW")).toHaveLength(0);
  expect(buttons("threads.prepare.author.startAgent")).toHaveLength(0);
  await act(async () => {
    buttons("Fictional workshop")[0]?.click();
    await Promise.resolve();
  });
  expect(prepare).toHaveBeenCalledExactlyOnceWith(
    { ...author(WORKSHOP.projectId), message: "authoring.ask.newItem" },
    { inPlace: true },
  );
  expect(startThread).not.toHaveBeenCalled();
});

it("starts the same new step in the project chosen instead, never in DMW's own", async () => {
  vi.mocked(startThread).mockResolvedValue({ threadId: "thread-1" } as Awaited<ReturnType<typeof startThread>>);
  const projects = [CORE, WORKSHOP];
  await show(preparationIn(WORKSHOP, projects));
  await act(async () => {
    buttons("threads.prepare.author.startAgent")[0]?.click();
    await Promise.resolve();
  });
  await settle();
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ projectId: WORKSHOP.projectId }));
});

it("in a project chosen where the person only reads, shows the grant they lack instead of Start", async () => {
  const projects = [CORE, READING];
  await show(preparationIn(READING, projects));
  expect(host.textContent).toContain("refusals.blocked.need");
  expect(buttons("threads.prepare.author.startAgent")).toHaveLength(0);
});

it("in DMW's own project with no other project, says so and offers New project where the installation allows it", async () => {
  creating.decision = allowed("");
  await show(preparationIn(CORE, [CORE]));
  expect(host.textContent).toContain("threads.start.noProject");
  expect(host.textContent).not.toContain("threads.start.coreReadOnly");
  expect(buttons("projects.menu.newProject")).toHaveLength(1);
  expect(buttons("threads.prepare.author.startAgent")).toHaveLength(0);
});

it("with no other project and no right to make one, says who can give it instead of New project", async () => {
  creating.decision = {
    refusal: "missing_permission",
    concern: "viewer",
    remedy: { needs: "create_project", holders: [], deciders: [], canRequest: false },
    projectId: null,
  };
  await show(preparationIn(CORE, [CORE]));
  expect(host.textContent).toContain("threads.start.noProject");
  expect(host.textContent).toContain("refusals.blocked.administrator");
  expect(buttons("projects.menu.newProject")).toHaveLength(0);
});

it("turns the server's DMW-core refusal of a direct address or a stale tab into the same choice, not a request for rights", async () => {
  const problem = {
    type: "urn:dmw:error:permission_denied",
    title: "",
    status: 403,
    instance: "/",
    code: "permission_denied",
    requestId: "fictional-request",
    detail: "",
    details: { refusal: "dmw_core", concern: "state", remedy: null, resource_kind: "project" },
  };
  vi.mocked(startThread).mockRejectedValue(new UiErrorException({ kind: "problem", problem }));
  const projects = [CORE, WORKSHOP];
  // The tab's decision was read before; the address names DMW's own project.
  await show(preparationIn(WORKSHOP, projects, CORE.projectId));
  const textarea = host.querySelector("textarea");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(textarea, "My own request");
    textarea?.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    buttons("threads.prepare.author.startAgent")[0]?.click();
    await Promise.resolve();
  });
  await settle();
  expect(host.textContent).toContain("refusals.dmw_core");
  expect(host.textContent).not.toContain("errors.permission_denied");
  expect(buttons("threads.prepare.author.startAgent")).toHaveLength(0);
  // The person's own message goes along; the refused preparation is replaced, not left open.
  await act(async () => {
    buttons("Fictional workshop")[0]?.click();
    await Promise.resolve();
  });
  expect(prepare).toHaveBeenCalledExactlyOnceWith(
    { ...author(WORKSHOP.projectId), message: "My own request" },
    { inPlace: true },
  );
});

it("follows each tab's own project: DMW's own offers the choice while a writable one offers Start", async () => {
  const projects = [CORE, WORKSHOP];
  await show(preparationIn(CORE, projects), preparationIn(WORKSHOP, projects));
  expect(host.textContent).toContain("refusals.dmw_core");
  expect(buttons("threads.prepare.author.startAgent")).toHaveLength(1);
});

// Spec: IM-PROJECTS (Johannes, 24 Nov 17:43: "man kann DMW items aber nehmen und davon ausgehen neue items erstellen"),
// audit E3: changing a DMW item from DMW's own project is not a dead end. The same change moves, item and way kept,
// to the project the person names, where its save makes that project's copy of the version that project pins (Sol R1 S2).
it("moves a change to a DMW item from DMW's own project to the project chosen, at the version it pins, keeping the way", async () => {
  const edit = {
    kind: "edit",
    projectId: CORE.projectId,
    returnTo: null,
    itemKind: "step",
    item: "step-1@a",
    name: "Fictional step",
    way: "by_hand",
  } as const;
  await show(
    tabIn(
      CORE,
      [CORE, WORKSHOP],
      createElement(AuthorPreparation, { intent: edit, requestKey: "request-edit", onStarted: () => undefined }),
    ),
  );
  expect(host.textContent).toContain("refusals.dmw_core");
  await act(async () => {
    buttons("Fictional workshop")[0]?.click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(prepare).toHaveBeenCalledExactlyOnceWith(
    { ...edit, projectId: WORKSHOP.projectId, item: "step-1@pinned" },
    { inPlace: true },
  );
  expect(startThread).not.toHaveBeenCalled();
});
