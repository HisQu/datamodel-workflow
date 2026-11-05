// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { ThreadPreparation } from "./threadIntent";
import { useThreadPreparation } from "./useThreadPreparation";

const workspaceOpen = vi.hoisted(() => vi.fn());
vi.mock("../../../shell/workspace", () => ({ useWorkspace: () => ({ open: workspaceOpen }) }));
vi.mock("../../../api/threads/threadsApi", () => ({ newClientKey: () => "request-1" }));

function preparation(): ThreadPreparation {
  const found: { preparation?: ThreadPreparation } = {};
  function Probe() {
    found.preparation = useThreadPreparation();
    return null;
  }
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  act(() => { createRoot(document.createElement("div")).render(createElement(Probe)); });
  if (found.preparation === undefined) throw new Error("no preparation");
  return found.preparation;
}

const letter = { document: { documentId: "letter-1", version: "v1" }, label: "Letter 1" };

it("starts work on a document with the shared content placement (Johannes, 5 Nov 17:51; F31, WA-10)", () => {
  preparation().prepare({ kind: "run", projectId: "fictional-project", returnTo: "/documents/letter-1@v1", workflow: null, entries: [letter], corpusVersion: "letters@c1" });
  expect(workspaceOpen).toHaveBeenCalledExactlyOnceWith(expect.stringMatching(/^\/threads\/new\?/), { placement: "content", replace: false });
});

// Spec: Johannes, 5 Nov 17:51: an explicitly named beside command keeps its placement.
it("keeps the explicit New run beside command beside", () => {
  workspaceOpen.mockClear();
  preparation().prepare({ kind: "run", projectId: "fictional-project", returnTo: "/documents/letter-1@v1", workflow: null, entries: [letter], corpusVersion: null }, { placement: "beside" });
  expect(workspaceOpen).toHaveBeenCalledExactlyOnceWith(expect.stringMatching(/^\/threads\/new\?/), { placement: "beside", replace: false });
});

it("starts work from the Threads list in place", () => {
  workspaceOpen.mockClear();
  preparation().prepare({ kind: "run", projectId: "fictional-project", returnTo: null, workflow: null, entries: [], corpusVersion: null });
  expect(workspaceOpen).toHaveBeenCalledExactlyOnceWith(expect.stringMatching(/^\/threads\/new\?/), { placement: "active", replace: false });
});

it("becomes the tab's current place when asked, as /threads becomes a new Thread's draft (F108)", () => {
  workspaceOpen.mockClear();
  preparation().prepare({ kind: "run", projectId: "fictional-project", returnTo: null, workflow: null, entries: [], corpusVersion: null }, { inPlace: true });
  expect(workspaceOpen).toHaveBeenCalledExactlyOnceWith(expect.stringMatching(/^\/threads\/new\?/), { placement: "active", replace: true });
});
