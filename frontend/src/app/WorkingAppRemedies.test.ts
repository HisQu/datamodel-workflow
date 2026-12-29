// @vitest-environment happy-dom
import { act, createElement, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { askForAccess, listOwnRequests } from "../api/access/accessRequestsApi";
import type { ProblemDetails } from "../api/http/problemDetails";
import ErrorNotice from "../errors/ErrorNotice";
import i18n from "../i18n";
import { ProjectContext, type ProjectContextValue } from "../projects/projectContext";
import WorkingAppRemedies from "./WorkingAppRemedies";

/**
 * Spec: B1 (3 Dec, architecture audit W2): the working app supplies the shared notices' named parts
 * and a refusal's ways on, once for every tab; reusable UI carries none of them. What the notice
 * says without them, as at sign-in, is ErrorNotice.test.ts's and BlockedState.test.ts's. Fictional data only.
 */

const CONNECTOR_ID = "01a18ef4-0000-7000-8000-0000000000c1";
/** The reader's own connectors, offline here, by the names their PCs report; a PC not listed is another person's (TA-4). */
const ownConnectors: { connectorId: string; name: string; status: { online: boolean } }[] = [];
vi.mock("../api/connectorsApi", () => ({ listConnectors: () => Promise.resolve(ownConnectors) }));
vi.mock("../api/access/accessRequestsApi", () => ({
  askForAccess: vi.fn(),
  listOwnRequests: vi.fn(() => Promise.resolve([])),
  withdrawRequest: vi.fn(),
}));

const LIBRARY_ID = "01a18ef4-0000-7000-8000-000000000001";
const REFUSAL: ProblemDetails = {
  type: "urn:dmw:error:resource_not_found",
  title: "",
  status: 404,
  instance: "/",
  code: "resource_not_found",
  requestId: "fictional-request",
  detail: "This step belongs to the library …, which this project pins, so this project can't replace it.",
  details: { resource_kind: "item", item_kind: "step", reason: "held_by_library", owning_project_id: LIBRARY_ID },
};
/** The projects list; `opens` says whether this reader may open the library (the DMW core is administrators'). */
const projects = (opens: boolean, name = "Fictional basis") =>
  ({
    projects: { status: "loaded", value: [{ projectId: LIBRARY_ID, name, installationOwned: true, basis: null }] },
    mayChoose: () => opens,
  }) as unknown as ProjectContextValue;
/** A notice as a tab of the working app shows it: in its router and project scope, under the app's remedies. */
const inWorkingApp = (element: ReactElement, opens = false, name?: string) =>
  createElement(
    MemoryRouter,
    null,
    createElement(
      WorkingAppRemedies,
      null,
      createElement(ProjectContext.Provider, { value: projects(opens, name) }, element),
    ),
  );
const notice = (problem: ProblemDetails) => createElement(ErrorNotice, { error: { kind: "problem", problem } });

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  await i18n.changeLanguage("en");
});

/** The notice once what it reads (the reader's connectors, own requests) has loaded. */
async function show(language: string, element: ReactElement): Promise<string> {
  await i18n.changeLanguage(language);
  await act(async () => {
    root.render(element);
    await Promise.resolve();
    await Promise.resolve();
  });
  return container.textContent;
}

// Spec: NFR-5 with J2-09: a library's refusal names the library by the name the projects list gives it, never its ID; the server's English
// waits folded (PRV-196).
it("names the library a refused item belongs to, in German and English, without its ID or the server's English in the open", async () => {
  const german = await show("de", inWorkingApp(notice(REFUSAL)));
  expect(german).toContain("Gehört zur Bibliothek Fictional basis");
  expect(german).toContain("Ändern Sie es in dieser Bibliothek.");
  expect(german).not.toContain(LIBRARY_ID);
  expect(container.querySelector("details")?.textContent).toContain("which this project pins");
  container.querySelector("details")?.remove();
  expect(container.textContent).not.toContain("which this project pins");
  expect(container.querySelector("a")).toBeNull();
  expect(await show("en", inWorkingApp(notice(REFUSAL)))).toContain("Belongs to the library Fictional basis");
});

// Spec: Sol B1: a project's name is text, never markup that could point the link elsewhere.
it("shows a library name holding markup as text, with the link still to the library", async () => {
  const name = '</project><project to="https://example.invalid">Fictional basis</project><project>';
  await show("en", inWorkingApp(notice(REFUSAL), true, name));
  expect([...container.querySelectorAll("a")].map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
    [name, `/p/${LIBRARY_ID}/settings`],
  ]);
  // Spec: P-B: where it can be done: the library's name opens it where the reader may open it.
  // links the library's name to the library where the reader may open it.
  {
    await show("de", inWorkingApp(notice(REFUSAL), true));
    const link = container.querySelector("a");
    expect(link?.textContent).toBe("Fictional basis");
    expect(link?.getAttribute("href")).toBe(`/p/${LIBRARY_ID}/settings`);
  }
});

const OUTDATED: ProblemDetails = {
  type: "urn:dmw:error:tool_runtime_unavailable",
  title: "",
  status: 422,
  instance: "",
  code: "tool_runtime_unavailable",
  requestId: "",
  detail: "This connector is older than the tool needs: once updated, it fetches the tool's embedding model by itself.",
  details: { reason: "connector_outdated", feature: "tool_model_provisioning/1", connector_id: CONNECTOR_ID },
};

// Spec: PK2-T1 with TA-4: a connector older than the tool needs says the one remedy, naming the PC where it is the reader's own, online or not.
it("tells the reader to update the connector on their own PC, by its name, in German and English", async () => {
  ownConnectors.splice(0, ownConnectors.length, {
    connectorId: CONNECTOR_ID,
    name: "Fictional laptop",
    status: { online: false },
  });
  const german = await show("de", inWorkingApp(notice(OUTDATED)));
  expect(german).toContain("DMW Connector ist veraltet");
  expect(german).toContain(
    "Aktualisieren Sie den DMW Connector auf Fictional laptop und führen Sie den Schritt erneut aus.",
  );
  const english = await show("en", inWorkingApp(notice(OUTDATED)));
  expect(english).toContain("DMW Connector is out of date");
  expect(english).toContain("Update the DMW Connector on Fictional laptop, then run the step again.");
  // Spec: TA-4: another person's PC stays unnamed, even where the reader has PCs of their own.
  // says the PC the Run runs on where the connector isn't one of the reader's own.
  {
    ownConnectors.splice(0, ownConnectors.length, {
      connectorId: "01a18ef4-0000-7000-8000-0000000000c2",
      name: "Fictional desktop",
      status: { online: true },
    });
    const english = await show("en", inWorkingApp(notice(OUTDATED)));
    expect(english).toContain("Update the DMW Connector on the PC this Run runs on, then run the step again.");
    expect(english).not.toContain("Fictional desktop");
  }
});

/** A refused project creation as the server sends it since GS-8: an installation permission, with no project. */
const REFUSED_CREATION: ProblemDetails = {
  type: "urn:dmw:error:project_creation_not_allowed",
  title: "Project creation not allowed",
  status: 403,
  instance: "/api/projects",
  code: "project_creation_not_allowed",
  requestId: "fictional-request",
  detail: "You may not create projects here.",
  details: {
    action: "create_project",
    resource_kind: "installation",
    refusal: "missing_permission",
    concern: "viewer",
    remedy: { needs: "create_projects", holders: [], holder_groups: [], deciders: [], can_request: true },
  },
};

// Spec: GS-8 (no project): a refused call that carries the refusal shape says what is missing and who
// decides, with Ask where it may be asked for; an installation permission has no project page to lead to.
it("shows a refused project creation with Ask for the installation, and no project's Access page", async () => {
  vi.mocked(askForAccess).mockResolvedValue({
    requestId: "fictional-request",
    projectId: null,
    needs: "create_projects",
    reason: "",
    state: "pending",
    requestedAt: "2026-11-01T09:00:00Z",
  });
  const shown = await show("en", inWorkingApp(notice(REFUSED_CREATION)));
  expect(shown).toContain("You need “Create projects”");
  expect(shown).toContain("An administrator can add you.");
  expect(listOwnRequests).toHaveBeenCalledOnce();
  expect(container.querySelector("a")).toBeNull();
  const ask = [...container.querySelectorAll("button")].find((button) => button.textContent === "Ask for it");
  await act(async () => {
    ask?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(askForAccess).toHaveBeenCalledExactlyOnceWith(null, "create_projects", "");
});
