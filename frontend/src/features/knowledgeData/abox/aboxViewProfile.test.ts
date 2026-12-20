// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getRoleItem, type ItemVersion } from "../../../api/content/itemsApi";
import { UiErrorException, type UiError } from "../../../errors/uiError";
import type { AboxViews } from "../../../vendor/regest-view/host";
import { NO_VIEW_PROFILE } from "../../../vendor/regest-view/statements/statementModel";
import { sharedProfile } from "../../../vendor/regest-view/statements/viewReads";
import { useAboxViews } from "./aboxViewProfile";

vi.mock("../../../api/content/itemsApi", async (original) => ({ ...(await original<object>()), getRoleItem: vi.fn() }));

const EX = "https://example.invalid/fictional#";
const unbound: UiError = {
  kind: "problem",
  problem: {
    type: "urn:dmw:error:resource_not_found",
    title: "",
    status: 404,
    detail: "",
    instance: "",
    code: "resource_not_found",
    requestId: "",
    details: { resource_kind: "role", role: "abox_view" },
  },
};
const view = (definition: ItemVersion["definition"], reference = "view@v1"): ItemVersion => ({
  reference,
  itemId: "view",
  kind: "artifact",
  name: "Fictional view",
  text: "",
  textIsTurtle: false,
  definition,
  markdown: null,
});
const viewNaming = (iri: string) => ({
  schema: "dmw-abox-view/1",
  content: { evidence: { classes: [`${EX}${iri}`] } },
});
const notBound = () => Promise.reject(new UiErrorException(unbound));

/** The views `useAboxViews` settles on for `commits` of `project`. */
async function viewsOf(project: string, commits: readonly string[]): Promise<AboxViews> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  let seen: AboxViews = { releases: new Map(), current: undefined };
  const Probe = () => {
    seen = useAboxViews(project, commits);
    return null;
  };
  const root = createRoot(document.createElement("div"));
  await act(async () => {
    root.render(createElement(Probe));
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
  act(() => {
    root.unmount();
  });
  return seen;
}

afterEach(() => {
  vi.mocked(getRoleItem).mockReset();
});

describe("each result reads with the document view of its own release (document-view.md DV-4, DV-5)", () => {
  it("reads the view a release binds; one whose project binds no view at all reads generically", async () => {
    // Spec: DV-4: the role, item and ontology come from the exact version recorded with each result, never the head;
    // DV-5: a project with no binding at all reads generically, a normal state.
    vi.mocked(getRoleItem).mockImplementation((_project, _role, commit) =>
      commit === "bound" ? Promise.resolve(view(viewNaming("Mention"))) : notBound(),
    );

    const views = await viewsOf("project-releases", ["unbound", "bound"]);

    expect(vi.mocked(getRoleItem).mock.calls.map((call) => call[2])).toEqual(
      expect.arrayContaining(["bound", "unbound", null]),
    );
    expect(views.releases.get("unbound")).toEqual({ kind: "generic" });
    expect(views.releases.get("bound")).toMatchObject({ kind: "bound", reference: "view@v1" });
    expect(sharedProfile(views, ["bound"]).evidenceClasses).toEqual(new Set([`${EX}Mention`]));
    expect(sharedProfile(views, ["unbound", "bound"])).toBe(NO_VIEW_PROFILE);
  });

  it("reads results older than the project's binding with its current view, as before, and lays a mixed page out by it", async () => {
    // Spec: document-view.md, recorded departure from DV-4: a release without its own binding reads with the project's
    // current one, so no stored result looks different; shared parts of a page whose releases differ use it too.
    vi.mocked(getRoleItem).mockImplementation((_project, _role, commit) => {
      if (commit === "older") return notBound();
      if (commit === "earlier-view") return Promise.resolve(view(viewNaming("Draft"), "view@v1"));
      return Promise.resolve(view(viewNaming("Mention"), "view@v2"));
    });

    const views = await viewsOf("project-with-history", ["older", "earlier-view"]);

    expect(views.releases.get("older")).toMatchObject({ kind: "bound", reference: "view@v2" });
    expect(views.releases.get("earlier-view")).toMatchObject({ kind: "bound", reference: "view@v1" });
    expect(sharedProfile(views, ["older"]).evidenceClasses).toEqual(new Set([`${EX}Mention`]));
    expect(sharedProfile(views, ["older", "earlier-view"]).evidenceClasses).toEqual(new Set([`${EX}Mention`]));
  });

  it("tells an invalid or unreadable view from no view, and still reads the document generically", async () => {
    // Spec: DV-5: an invalid or unreadable binding shows one compact warning and leaves the reader usable.
    vi.mocked(getRoleItem).mockImplementation((_project, _role, commit) =>
      commit === "failing"
        ? Promise.reject(new UiErrorException({ kind: "serverUnreachable" }))
        : commit === null
          ? notBound()
          : Promise.resolve(view({ schema: "dmw-term-glossary/1", content: { terms: [] } })),
    );

    const views = await viewsOf("project-broken", ["failing", "other-artifact"]);

    expect(views.releases.get("failing")).toEqual({ kind: "unreadable" });
    expect(views.releases.get("other-artifact")).toEqual({ kind: "unreadable" });
    expect(sharedProfile(views, ["failing", "other-artifact"])).toBe(NO_VIEW_PROFILE);
  });
});
