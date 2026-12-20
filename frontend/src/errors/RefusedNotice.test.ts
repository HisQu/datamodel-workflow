// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listOwnRequests } from "../api/access/accessRequestsApi";
import type { ProblemDetails } from "../api/http/problemDetails";
import i18n from "../i18n";
import ErrorNotice from "./ErrorNotice";

vi.mock("../api/access/accessRequestsApi", () => ({ listOwnRequests: vi.fn(() => Promise.resolve([])) }));

/** A refused project creation as the server sends it since GS-8: its code, with the one refusal shape. */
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

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
});

// Spec: GS-8 and the lead's brief (21923ae51): a refused call that carries the refusal shape says
// what is missing and who decides, as every refusal does. Outside the working app, as at sign-in,
// that is all: Ask is the working app's (app/WorkingAppRemedies.test.ts), and nothing is looked up.
it("shows a refused project creation as what is missing and who can add one, and outside the working app only that", async () => {
  await act(async () => {
    root.render(createElement(ErrorNotice, { error: { kind: "problem", problem: REFUSED_CREATION } }));
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(container.textContent).toContain("You need “Create projects”");
  expect(container.textContent).toContain("An administrator can add you.");
  expect(container.querySelector("button, textarea")).toBeNull();
  expect(listOwnRequests).not.toHaveBeenCalled();
});
