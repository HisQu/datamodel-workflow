// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { listCorpora } from "../../../api/content/corporaApi";
import { readSearchEngine, searchCorpora } from "../../../api/content/searchApi";
import { UiErrorException } from "../../../errors/uiError";
import { TYPING_PAUSE_MILLISECONDS } from "../../../shared/loading/afterTypingPause";
import CorpusSearch, { type CorpusHitAction } from "./CorpusSearch";

vi.mock("../../../api/content/corporaApi", () => ({ listCorpora: vi.fn() }));
const workspaceOpen = vi.hoisted(() => vi.fn());
vi.mock("../../../shell/workspace/useWorkspace", () => ({ useWorkspace: () => ({ open: workspaceOpen }) }));
vi.mock("../../../api/content/searchApi", async (original) => ({ ...await original(), readSearchEngine: vi.fn(), searchCorpora: vi.fn() }));

const LIGHT_MODE_HELP = "Fuzzy words need the full search. This installation runs the light search";
const COMMIT = "c".repeat(40);
const corpus = (corpusId: string, name: string) => ({ corpusId, name, latestVersion: { collectionId: corpusId, commit: COMMIT }, segmentation: {} });
let host: HTMLDivElement;
let root: Root;
const onSelectHit = vi.fn();

async function render(engine: string, features: readonly string[], hitAction: CorpusHitAction = { kind: "pick", onPick: onSelectHit }) {
  vi.mocked(readSearchEngine).mockResolvedValue({ engine, features });
  await act(async () => { await Promise.resolve(); root.render(createElement(MemoryRouter, null, createElement(CorpusSearch, { projectId: "project", hitAction }))); });
}
async function type(value: string) {
  const control = host.querySelector("input[type=search]");
  if (!(control instanceof HTMLInputElement)) throw new Error("Missing query field");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(control, value);
    control.dispatchEvent(new Event("input", { bubbles: true }));
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
  });
}

beforeEach(async () => {
  vi.useFakeTimers();
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(listCorpora).mockResolvedValue([corpus("letters", "Fictional letters"), corpus("charters", "Fictional charters")]);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); vi.clearAllMocks(); vi.useRealTimers(); });

it("says ahead of time that light mode has no fuzzy words, and only there", async () => {
  await render("sqlite_fts5", []);
  expect(host.querySelector("details")?.textContent).toContain(LIGHT_MODE_HELP);
  await act(async () => { await Promise.resolve(); root.render(createElement("div")); });
  await render("mongodb_search", ["fuzzy"]);
  expect(host.querySelector("details")?.textContent).toContain("word~1");
  expect(host.querySelector("details")?.textContent).not.toContain(LIGHT_MODE_HELP);
});

it("explains a refused fuzzy query plainly", async () => {
  vi.mocked(searchCorpora).mockRejectedValue(new UiErrorException({ kind: "problem", problem: {
    type: "urn:dmw:error:invalid_value", title: "", status: 400, detail: "", instance: "/", code: "invalid_value", requestId: "",
    details: { field: "query", search_feature: "fuzzy", search_engine: "sqlite_fts5" },
  } }));
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  await render("sqlite_fts5", []);
  await type("charter~1");
  expect(host.textContent).toContain("Remove the ~ and search again.");
});

it("searches the ticked corpora and hands a hit to the host", async () => {
  const hit = { corpusVersion: { collectionId: "letters", commit: COMMIT }, document: { documentId: "doc-1", version: "b".repeat(40) }, segmentPath: "part.1", documentKey: "Letter 1", snippet: "the [charter]", attached: [], byKey: false };
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [hit.corpusVersion], engine: { engine: "mongodb_search", features: ["fuzzy"] }, hits: [hit] });
  await render("mongodb_search", ["fuzzy"]);
  const charters = [...host.querySelectorAll("label")].find((label) => label.textContent === "Fictional charters")?.querySelector("input");
  await act(async () => { await Promise.resolve(); charters?.click(); });
  await type("charter");
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1]).toMatchObject({ query: "charter", scope: { corpusIds: ["letters"], versions: [] } });
  const row = [...host.querySelectorAll("li button")][0];
  expect(row?.textContent).toContain("Fictional letters");
  expect(row?.querySelector("mark")?.textContent).toBe("charter");
  await act(async () => { await Promise.resolve(); (row as HTMLButtonElement | undefined)?.click(); });
  expect(onSelectHit).toHaveBeenCalledWith(hit);
});

it("shows a hit that opens a page as a link, so Ctrl+click and a middle click open it in a new tab, and offers new tab and beside (F90 Q2, TR-B4-02)", async () => {
  const hit = { corpusVersion: { collectionId: "letters", commit: COMMIT }, document: { documentId: "doc-1", version: "b".repeat(40) }, segmentPath: null, documentKey: "Letter 1", snippet: "the [charter]", attached: [], byKey: false };
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [hit.corpusVersion], engine: { engine: "mongodb_search", features: ["fuzzy"] }, hits: [hit] });
  await render("mongodb_search", ["fuzzy"], { kind: "open", routeOf: () => "/documents/doc-1@b" });
  await type("charter");
  expect(host.querySelector("li a")?.getAttribute("href")).toBe("/documents/doc-1@b");
  const button = (label: string) => host.querySelector<HTMLButtonElement>(`li button[aria-label="${label}"]`);
  await act(async () => { button("Open in new tab")?.click(); await Promise.resolve(); });
  await act(async () => { button("Open beside")?.click(); await Promise.resolve(); });
  expect(workspaceOpen.mock.calls).toEqual([["/documents/doc-1@b", { placement: "newTab" }], ["/documents/doc-1@b", { placement: "beside" }]]);
});
