// @vitest-environment jsdom
import { createElement } from "react";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getRoleItem, type ItemVersion } from "../../../api/content/itemsApi";
import { UiErrorException, type UiError } from "../../../errors/uiError";
import { NO_VIEW_PROFILE } from "./aboxViewModel";
import { sharedProfile, useAboxViews, type ViewRead } from "./aboxViewProfile";

vi.mock("../../../api/content/itemsApi", async (original) => ({ ...(await original<object>()), getRoleItem: vi.fn() }));

const EX = "https://example.invalid/fictional#";
const unbound: UiError = { kind: "problem", problem: { type: "urn:dmw:error:resource_not_found", title: "", status: 404, detail: "", instance: "", code: "resource_not_found", requestId: "", details: { resource_kind: "role", role: "abox_view" } } };
const view = (definition: ItemVersion["definition"]): ItemVersion => ({ reference: "view@v1", itemId: "view", kind: "artifact", name: "Fictional view", text: "", textIsTurtle: false, definition, markdown: null });
const VIEW = { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${EX}Mention`] } } };

/** The views `useAboxViews` settles on for `commits` of `project`. */
async function viewsOf(project: string, commits: readonly string[]): Promise<ReadonlyMap<string, ViewRead>> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  let seen: ReadonlyMap<string, ViewRead> = new Map();
  const Probe = () => { seen = useAboxViews(project, commits); return null; };
  const root = createRoot(document.createElement("div"));
  await act(async () => { root.render(createElement(Probe)); await Promise.resolve(); });
  await act(async () => { await Promise.resolve(); });
  act(() => { root.unmount(); });
  return seen;
}

afterEach(() => { vi.mocked(getRoleItem).mockReset(); });

describe("each result reads with the document view of its own release (document-view.md DV-4, DV-5)", () => {
  it("reads the view bound at each result's content version: one older than the binding reads generically", async () => {
    // Spec: DV-4: the role, item and ontology come from the exact version recorded with each result, never the head;
    // an older result without a binding gets the generic view, a normal state.
    vi.mocked(getRoleItem).mockImplementation((_project, _role, commit) => (commit === "older" ? Promise.reject(new UiErrorException(unbound)) : Promise.resolve(view(VIEW))));

    const views = await viewsOf("project-releases", ["older", "bound"]);

    expect(vi.mocked(getRoleItem).mock.calls.map((call) => call[2]).sort()).toEqual(["bound", "older"]);
    expect(views.get("older")).toEqual({ kind: "generic" });
    expect(views.get("bound")).toMatchObject({ kind: "bound", reference: "view@v1" });
    // A page of both releases lays its shared parts out generically; one of the bound release alone, by its view.
    expect(sharedProfile(views, ["older", "bound"])).toBe(NO_VIEW_PROFILE);
    expect(sharedProfile(views, ["bound"]).evidenceClasses).toEqual(new Set([`${EX}Mention`]));
  });

  it("tells an invalid or unreadable view from no view, and still reads the document generically", async () => {
    // Spec: DV-5: an invalid or unreadable binding shows one compact warning and leaves the reader usable.
    vi.mocked(getRoleItem).mockImplementation((_project, _role, commit) => (commit === "failing"
      ? Promise.reject(new UiErrorException({ kind: "serverUnreachable" }))
      : Promise.resolve(view({ schema: "dmw-term-glossary/1", content: { terms: [] } }))));

    const views = await viewsOf("project-broken", ["failing", "other-artifact"]);

    expect(views.get("failing")).toEqual({ kind: "unreadable" });
    expect(views.get("other-artifact")).toEqual({ kind: "unreadable" });
    expect(sharedProfile(views, ["failing", "other-artifact"])).toBe(NO_VIEW_PROFILE);
  });
});
