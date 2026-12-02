// @vitest-environment happy-dom
import { act, createElement, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../i18n";
import type { ProblemDetails } from "../api/http/problemDetails";
import { ProjectContext, type ProjectContextValue } from "../projects/projectContext";
import ErrorNotice from "./ErrorNotice";

const CONNECTOR_ID = "01a18ef4-0000-7000-8000-0000000000c1";
/** The reader's own connectors, offline here, by the names their PCs report; a PC not listed is another person's (TA-4). */
const ownConnectors: { connectorId: string; name: string; status: { online: boolean } }[] = [];
vi.mock("../api/connectorsApi", () => ({ listConnectors: () => Promise.resolve(ownConnectors) }));

/**
 * Spec: NFR-5 with J2-09: the one error presenter says a library's refusal in the reader's
 * language, naming the library by the name the projects list gives it, never its ID or the
 * server's English, with the request's reference. Fictional data only.
 */

const LIBRARY_ID = "01a18ef4-0000-7000-8000-000000000001";
const REFUSAL: ProblemDetails = {
  type: "urn:dmw:error:resource_not_found", title: "", status: 404, instance: "/", code: "resource_not_found", requestId: "fictional-request",
  detail: "This step belongs to the library …, which this project pins, so this project can't replace it.",
  details: { resource_kind: "item", item_kind: "step", reason: "held_by_library", owning_project_id: LIBRARY_ID },
};
/** The projects list; `opens` says whether this reader may open the library (the DMW core is administrators'). */
const projects = (opens: boolean, name = "Fictional basis") => ({ projects: { status: "loaded", value: [{ projectId: LIBRARY_ID, name, installationOwned: true, basis: null }] }, mayChoose: () => opens }) as unknown as ProjectContextValue;
const inProjects = (opens: boolean, element: ReactElement, name?: string) => createElement(MemoryRouter, null, createElement(ProjectContext.Provider, { value: projects(opens, name) }, element));

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  act(() => { root.unmount(); });
  container.remove();
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

async function show(language: string, element: ReactElement): Promise<string> {
  await i18n.changeLanguage(language);
  act(() => { root.render(element); });
  return container.textContent;
}

// Spec (live, 30 Nov; Sol round 4): a request that got no answer in time says only that, in German
// and English: the server may be busy, say with a large import; never that it is known to run.
it("says a request got no answer in time, in German and English, without claiming the server runs", async () => {
  const timedOut = () => createElement(MemoryRouter, null, createElement(ErrorNotice, { error: { kind: "serverTimedOut" } }));
  const german = await show("de", timedOut());
  expect(german).toContain("Keine rechtzeitige Antwort");
  expect(german).toContain("Der Server hat nicht rechtzeitig geantwortet. Vielleicht ist er ausgelastet, etwa durch einen großen Import");
  const english = await show("en", timedOut());
  expect(english).toContain("No answer in time");
  expect(english).toContain("The server did not answer in time. It may be busy, for example with a large import");
  expect(`${german} ${english}`).not.toMatch(/läuft|runs|running/);
});

const notice = () => createElement(ErrorNotice, { error: { kind: "problem", problem: REFUSAL } });

it("names the library a refused item belongs to, in German and English, without its ID or the server's English", async () => {
  const german = await show("de", inProjects(false, notice()));
  expect(german).toContain("Gehört zur Bibliothek Fictional basis");
  expect(german).toContain("Ändern Sie es in dieser Bibliothek.");
  expect(german).not.toContain(LIBRARY_ID);
  expect(german).not.toContain("which this project pins");
  expect(container.querySelector("a")).toBeNull();
  const english = await show("en", inProjects(false, notice()));
  expect(english).toContain("Belongs to the library Fictional basis");
});

// Spec: P-B: where it can be done: the library's name opens it where the reader may open it.
it("links the library's name to the library where the reader may open it", async () => {
  await show("de", inProjects(true, notice()));
  const link = container.querySelector("a");
  expect(link?.textContent).toBe("Fictional basis");
  expect(link?.getAttribute("href")).toBe(`/p/${LIBRARY_ID}/settings`);
});

// Spec: Sol B1: a project's name is text, never markup that could point the link elsewhere.
it("shows a library name holding markup as text, with the link still to the library", async () => {
  const name = '</project><project to="https://example.invalid">Fictional basis</project><project>';
  await show("en", inProjects(true, notice(), name));
  const links = [...container.querySelectorAll("a")];
  expect(links.map((link) => [link.textContent, link.getAttribute("href")])).toEqual([[name, `/p/${LIBRARY_ID}/settings`]]);
});

it("says another project's library where the projects list is not at hand, with the request's reference", async () => {
  const shown = await show("de", notice());
  expect(shown).toContain("Gehört zur Bibliothek eines anderen Projekts");
  expect(shown).toContain("fictional-request");
});

const OUTDATED: ProblemDetails = {
  type: "urn:dmw:error:tool_runtime_unavailable", title: "", status: 422, instance: "", code: "tool_runtime_unavailable", requestId: "",
  detail: "This connector is older than the tool needs: once updated, it fetches the tool's embedding model by itself.",
  details: { reason: "connector_outdated", feature: "tool_model_provisioning/1", connector_id: CONNECTOR_ID },
};
const outdated = () => createElement(ErrorNotice, { error: { kind: "problem", problem: OUTDATED } });

/** The notice once the reader's connectors have loaded. */
async function shownLoaded(language: string, element: ReactElement): Promise<string> {
  await show(language, element);
  await act(async () => { await Promise.resolve(); });
  return container.textContent;
}

// Spec: PK2-T1 with TA-4: a connector older than the tool needs says the one remedy, naming the PC where it is the reader's own, online or not.
it("tells the reader to update the connector on their own PC, by its name, in German and English", async () => {
  ownConnectors.splice(0, ownConnectors.length, { connectorId: CONNECTOR_ID, name: "Fictional laptop", status: { online: false } });
  const german = await shownLoaded("de", outdated());
  expect(german).toContain("DMW Connector ist veraltet");
  expect(german).toContain("Aktualisieren Sie den DMW Connector auf Fictional laptop und führen Sie den Schritt erneut aus.");
  expect(german).not.toContain("Laufzeit des Werkzeugs");
  const english = await shownLoaded("en", outdated());
  expect(english).toContain("DMW Connector is out of date");
  expect(english).toContain("Update the DMW Connector on Fictional laptop, then run the step again.");
});

// Spec: PK2-T1 taste round (P3): the server's technical explanation folds under its own label, never a second bare "Details" beside the step's.
it("folds the server's explanation under its own label", async () => {
  await shownLoaded("de", outdated());
  expect(container.querySelector("summary")?.textContent).toBe("Technische Details");
  await shownLoaded("en", outdated());
  expect(container.querySelector("summary")?.textContent).toBe("Technical details");
});

it("says the PC the Run runs on where the connector isn't the reader's own", async () => {
  ownConnectors.splice(0, ownConnectors.length);
  expect(await shownLoaded("en", outdated())).toContain("Update the DMW Connector on the PC this Run runs on, then run the step again.");
});

/** A write Accounts refused, as `AccessControl.require` sends it: the refusal's code and no remedy. */
const accessRefusal = (refusal: string): ProblemDetails => ({
  type: "urn:dmw:error:permission_denied", title: "", status: 403, instance: "/", code: "permission_denied", requestId: "fictional-request", detail: "",
  details: { action: "propose_change", resource_kind: "project", refusal, concern: refusal === "missing_permission" ? "viewer" : "state", remedy: null },
});
const refusedNotice = (refusal: string) => createElement(MemoryRouter, null, createElement(ErrorNotice, { error: { kind: "problem", problem: accessRefusal(refusal) } }));

// Spec: GS-8 and IM-PROJECTS (24 Nov): a refusal says its true reason; DMW's own project is read-only for
// everyone, so no administrator is named as the way to open it.
it("says DMW's own project is read-only, in English and German, never to ask an administrator", async () => {
  const english = await show("en", refusedNotice("dmw_core"));
  expect(english).toContain("DMW's own project is read-only.");
  expect(english).not.toContain("administrator");
  const german = await show("de", refusedNotice("dmw_core"));
  expect(german).toContain("Das eigene Projekt von DMW ist schreibgeschützt.");
  expect(german).not.toContain("Projektadministration");
});

it("asks for a project administrator only when a grant is really missing", async () => {
  expect(await show("en", refusedNotice("missing_permission"))).toContain("Ask a project administrator");
  expect(await show("en", refusedNotice("project_not_active"))).toContain("This project isn't active.");
});
