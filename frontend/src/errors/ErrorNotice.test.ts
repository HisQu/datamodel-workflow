// @vitest-environment happy-dom
import { act, createElement, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../i18n";
import type { ProblemDetails } from "../api/http/problemDetails";
import { ProjectContext, type ProjectContextValue } from "../projects/projectContext";
import ErrorNotice from "./ErrorNotice";

/**
 * Spec: NFR-5 with J2-09: the one error presenter says a library's refusal in the reader's
 * language, naming the library by the name the projects list gives it, never its ID or the
 * server's English; a compact notice keeps the request's reference. Fictional data only.
 */

const LIBRARY_ID = "01a18ef4-0000-7000-8000-000000000001";
const REFUSAL: ProblemDetails = {
  type: "urn:dmw:error:resource_not_found", title: "", status: 404, instance: "/", code: "resource_not_found", requestId: "fictional-request",
  detail: "This step belongs to the library …, which this project pins, so this project can't replace it.",
  details: { resource_kind: "item", item_kind: "step", reason: "held_by_library", owning_project_id: LIBRARY_ID },
};
const PROJECTS = { projects: { status: "loaded", value: [{ projectId: LIBRARY_ID, name: "Fictional basis", installationOwned: true, basis: null }] } } as unknown as ProjectContextValue;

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

const notice = (compact: boolean) => createElement(ErrorNotice, { error: { kind: "problem", problem: REFUSAL }, compact });

it("names the library a refused item belongs to, in German and English, without its ID or the server's English", async () => {
  const german = await show("de", createElement(ProjectContext.Provider, { value: PROJECTS }, notice(false)));
  expect(german).toContain("Gehört zur Bibliothek Fictional basis");
  expect(german).toContain("Leiten Sie eine eigene Fassung dieses Projekts ab");
  expect(german).not.toContain(LIBRARY_ID);
  expect(german).not.toContain("which this project pins");
  const english = await show("en", createElement(ProjectContext.Provider, { value: PROJECTS }, notice(false)));
  expect(english).toContain("Belongs to the library Fictional basis");
});

it("says another project's library where the projects list is not at hand, and keeps the reference when compact", async () => {
  const shown = await show("de", notice(true));
  expect(shown).toContain("Gehört zur Bibliothek eines anderen Projekts");
  expect(shown).toContain("fictional-request");
});
