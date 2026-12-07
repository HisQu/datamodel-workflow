// @vitest-environment happy-dom
import { act, createElement, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../i18n";
import type { ProblemDetails } from "../api/http/problemDetails";
import ErrorNotice from "./ErrorNotice";

/**
 * Spec: NFR-5: the one error presenter says each error in the reader's language. Here as outside
 * the working app, as at sign-in: the names the working app supplies (a project, one's own PC) and
 * a refusal's ways on are app/WorkingAppRemedies.test.ts's. Fictional data only.
 */

const LIBRARY_ID = "01a18ef4-0000-7000-8000-000000000001";
const REFUSAL: ProblemDetails = {
  type: "urn:dmw:error:resource_not_found", title: "", status: 404, instance: "/", code: "resource_not_found", requestId: "fictional-request",
  detail: "This step belongs to the library …, which this project pins, so this project can't replace it.",
  details: { resource_kind: "item", item_kind: "step", reason: "held_by_library", owning_project_id: LIBRARY_ID },
};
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

const notice = () => createElement(ErrorNotice, { error: { kind: "problem", problem: REFUSAL } });

it("says another project's library where the projects list is not at hand, with the request's reference", async () => {
  const shown = await show("de", notice());
  expect(shown).toContain("Gehört zur Bibliothek eines anderen Projekts");
  expect(shown).toContain("fictional-request");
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
