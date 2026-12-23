// @vitest-environment happy-dom
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as corporaApi from "../../../api/content/corporaApi";
import * as searchApi from "../../../api/content/searchApi";
import * as sourcesApi from "../../../api/content/sourcesApi";
import { TYPING_PAUSE_MILLISECONDS } from "../../../shared/loading/afterTypingPause";
import "../../../i18n";
import CorpusSelectionProvider from "../corpus/CorpusSelectionProvider";
import { READ_THROUGH } from "../document/sourceDocumentCache";
import { SourceDocumentContext } from "../document/useSourceDocument";
import SourcesSidebar from "./SourcesSidebar";

// The letters declare a short form for their keys (`key_forms`), the plays none.
const corpusOf = (corpusId: string, name: string) => ({
  corpusId, name, latestVersion: { collectionId: corpusId, commit: "v1" }, segmentation: {},
  segmentTypes: ["head", "subentry"], unitTypes: [], writesShortKeys: corpusId === "letters", segmentLabels: {},
});
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "project" }),
  chosenProjectDecision: () => ({ refusal: "missing_permission", concern: "viewer", remedy: null, projectId: null }),
}));
vi.mock("../import/useImportPreparation", () => ({ useImportPreparation: () => null }));
const workspaceOpen = vi.hoisted(() => vi.fn());
vi.mock("../../../shell/workspace/useWorkspace", () => ({ useWorkspace: () => ({ open: workspaceOpen, addressOf: (route: string) => route }) }));
vi.mock("../../../api/content/corporaApi", () => ({
  listCorpora: vi.fn(() => Promise.resolve([corpusOf("letters", "Fictional letters"), corpusOf("plays", "Fictional plays")])),
}));
vi.mock("../../../api/content/sourcesApi", () => ({
  listSourceDocuments: vi.fn(({ corpusVersion }: { corpusVersion: { collectionId: string; commit: string } }) => Promise.resolve({
    corpusVersion, totalDocumentCount: 1, documents: [{
      ref: { documentId: `${corpusVersion.collectionId}-1`, version: "d1" }, key: `${corpusVersion.collectionId} 1`,
      shortKey: corpusVersion.collectionId === "letters" ? "L/1" : null, attached: corpusVersion.collectionId === "letters" ? [ANNOTATED] : [],
    }],
  })),
  pickRandomDocument: vi.fn(),
  // The open document's read names its corpus: "plays-77" lies in "plays" (E11).
  readSourceDocument: vi.fn((ref: { documentId: string; version: string }) => Promise.resolve({
    ref, corpusId: ref.documentId.split("-")[0], key: ref.documentId, metadata: {}, fullText: "", segments: [],
  })),
}));
vi.mock("../../../api/content/searchApi", async (original) => ({
  ...await original(),
  readSearchEngine: vi.fn(() => Promise.resolve({ engine: "sqlite_fts5", features: [] })),
  searchCorpora: vi.fn(),
}));

let host: HTMLDivElement;
let root: Root;

let shownPath = "";
function PathProbe() {
  const { pathname } = useLocation();
  useEffect(() => { shownPath = pathname; }, [pathname]);
  return null;
}

async function render(start = "/documents") {
  await act(async () => { root.render(createElement(MemoryRouter, { initialEntries: [start] }, createElement(SourceDocumentContext.Provider, { value: READ_THROUGH }, createElement(CorpusSelectionProvider, null, createElement(SourcesSidebar), createElement(PathProbe))))); await Promise.resolve(); });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
}
const ANNOTATED = { kind: "https://w3id.org/hisqu/dmw/process#Annotation", state: "https://w3id.org/hisqu/dmw/process#Accepted" };
const loadedCorpora = () => vi.mocked(sourcesApi.listSourceDocuments).mock.calls.map(([query]) => query.corpusVersion.collectionId);
const corpusSection = (name: string) => host.querySelector<HTMLElement>(`section[aria-label="${name}"]`);
async function unfoldCorpus(name: string) {
  const arrow = corpusSection(name)?.querySelector<HTMLButtonElement>("button[aria-expanded]");
  await act(async () => { arrow?.click(); await Promise.resolve(); });
}

beforeEach(() => {
  window.localStorage.clear();
  vi.mocked(sourcesApi.listSourceDocuments).mockClear();
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  host.remove();
  vi.useRealTimers();
});

describe("Documents sidebar with several corpora", () => {
  // Spec: F20, corpora can be deselected so the sidebar's preview and fetching leave them out.
  it("lists every corpus, and a hidden one is neither listed nor loaded, also after a reload", async () => {
    await render();
    expect(loadedCorpora().sort()).toEqual(["letters", "plays"]);
    expect(host.textContent).toContain("plays 1");

    const plays = [...host.querySelectorAll<HTMLLabelElement>("label")].find((label) => label.textContent === "Fictional plays");
    await act(async () => { plays?.querySelector("input")?.click(); await Promise.resolve(); });
    expect(host.textContent).not.toContain("plays 1");
    expect(host.textContent).toContain("letters 1");

    act(() => { root.unmount(); });
    vi.mocked(sourcesApi.listSourceDocuments).mockClear();
    root = createRoot(host);
    await render();
    expect(loadedCorpora()).toEqual(["letters"]);
  });

  // Spec: F41: previous, random and next sit at the very top of the sidebar, once, for the corpus worked in.
  it("puts one set of previous, random and next above everything else, for the corpus worked in", async () => {
    window.localStorage.setItem("dmw.selectedCorpus.project", "plays");
    await render();
    const sidebar = host.firstElementChild;
    const randomButtons = [...host.querySelectorAll("button")].filter((button) => button.textContent === "Random");
    expect(randomButtons).toHaveLength(1);
    expect(sidebar?.firstElementChild?.contains(randomButtons[0] ?? null)).toBe(true);
    expect(loadedCorpora().filter((corpus) => corpus === "plays")).toHaveLength(1);
  });

  // Spec: F41 with Sol S1 and S4: the open document's corpus is the one browsed, however it was opened,
  // and only in this pane: the stored choice both split panes share stays as it was.
  it("browses the open document's corpus, not the one remembered, without rewriting the shared choice", async () => {
    window.localStorage.setItem("dmw.selectedCorpus.project", "letters");
    await render("/documents/plays-1@d1");
    await act(async () => { await Promise.resolve(); });
    // Opening a document writes nothing shared; using the buttons is working in that corpus.
    expect(window.localStorage.getItem("dmw.selectedCorpus.project")).toBe("letters");
    const random = [...host.querySelectorAll("button")].find((button) => button.textContent === "Random");
    await act(async () => { random?.click(); await Promise.resolve(); });
    expect(vi.mocked(sourcesApi.pickRandomDocument).mock.lastCall?.[0]).toEqual({ collectionId: "plays", commit: "v1" });
    // F88 (Sol S3), F141: Random draws from the documents the list keeps, the population its count is of.
    const listedWith = vi.mocked(sourcesApi.listSourceDocuments).mock.calls.find(([query]) => query.corpusVersion.collectionId === "plays")?.[0];
    expect(vi.mocked(sourcesApi.pickRandomDocument).mock.lastCall?.[2]).toEqual({ attached: listedWith?.attached, segmentType: listedWith?.segmentType });
  });

  // Spec: F41 with start-corpus' E11: a document opened by reference that lies beyond its corpus's
  // loaded page still makes the buttons browse its own corpus, as its read names it.
  it("browses the corpus a document opened by reference lies in, beyond the loaded page", async () => {
    window.localStorage.setItem("dmw.selectedCorpus.project", "letters");
    await render("/documents/plays-77@d77");
    const random = [...host.querySelectorAll("button")].find((button) => button.textContent === "Random");
    await act(async () => { random?.click(); await Promise.resolve(); });
    expect(vi.mocked(sourcesApi.pickRandomDocument).mock.lastCall?.[0]).toEqual({ collectionId: "plays", commit: "v1" });
  });

  // Spec: F20 with WA-10's split view, whose panes are separate windows sharing one stored choice.
  it("keeps the other pane's choice when this one hides a corpus", async () => {
    await render();
    // The other pane hides the letters.
    window.localStorage.setItem("dmw.hiddenCorpora.project", JSON.stringify(["letters"]));
    await act(async () => { window.dispatchEvent(new StorageEvent("storage", { key: "dmw.hiddenCorpora.project" })); await Promise.resolve(); });
    expect(host.textContent).not.toContain("letters 1");

    const plays = [...host.querySelectorAll<HTMLLabelElement>("label")].find((label) => label.textContent === "Fictional plays");
    await act(async () => { plays?.querySelector("input")?.click(); await Promise.resolve(); });
    expect(JSON.parse(window.localStorage.getItem("dmw.hiddenCorpora.project") ?? "[]")).toEqual(["letters", "plays"]);
  });

  // Spec: WA-12: an import in the other pane's preparation makes a corpus this pane must list.
  it("reads the corpora again when the other pane changed them", async () => {
    await render();
    const before = vi.mocked(corporaApi.listCorpora).mock.calls.length;
    await act(async () => { window.dispatchEvent(new StorageEvent("storage", { key: "dmw.corporaChanged.project" })); await Promise.resolve(); });
    expect(vi.mocked(corporaApi.listCorpora).mock.calls.length).toBe(before + 1);
  });

  // Spec: F88: each listed document shows its most developed form, as the server names it; the
  // lists ask the server with the search's filter and the chosen order, and never narrow a page themselves (W-02).
  it("shows each document's most developed form and lists in the chosen order", async () => {
    await render();
    const letters = [...host.querySelectorAll("li")].find((item) => item.textContent.includes("letters 1"));
    expect(letters?.textContent).toContain("Annotation");
    expect([...host.querySelectorAll("li")].find((item) => item.textContent.includes("plays 1"))?.textContent).toBe("plays 1");
    expect(vi.mocked(sourcesApi.listSourceDocuments).mock.calls.every(([query]) => query.order === "creation" && query.attached?.kind === "with" && query.attached.kinds.length === 0)).toBe(true);

    await unfoldCorpus("Fictional letters");
    const order = corpusSection("Fictional letters")?.querySelector<HTMLSelectElement>("select") ?? null;
    await act(async () => {
      if (order !== null) { order.value = "key"; order.dispatchEvent(new Event("change", { bubbles: true })); }
      await Promise.resolve();
    });
    expect(vi.mocked(sourcesApi.listSourceDocuments).mock.calls.filter(([query]) => query.order === "key").map(([query]) => query.corpusVersion.collectionId).sort()).toEqual(["letters", "plays"]);
  });

  // Spec: F20, F31: the one search sits in the Documents sidebar, over the corpora switched on, and a hit opens its document.
  it("searches the shown corpora from the sidebar and opens a hit", async () => {
    vi.mocked(searchApi.searchCorpora).mockResolvedValue({ corpusVersions: [LETTER_HIT.corpusVersion], engine: { engine: "sqlite_fts5", features: [] }, cleared: false, total: 0, nextOffset: null, index: "ready", hits: [LETTER_HIT] });
    window.localStorage.setItem("dmw.hiddenCorpora.project", JSON.stringify(["plays"]));
    await render();
    await search("charter");
    expect(vi.mocked(searchApi.searchCorpora).mock.lastCall?.[1]).toMatchObject({ query: "charter", scope: { corpusIds: ["letters"] } });
    // F140, Johannes 5 Nov 17:51: the whole document follows the workspace's content preference.
    const row = [...host.querySelectorAll<HTMLAnchorElement>("li a")].find((link) => link.textContent.includes("charter"));
    await act(async () => { row?.click(); await Promise.resolve(); });
    expect(workspaceOpen.mock.lastCall).toEqual(["/documents/letters-1@d1", { placement: "content" }]);
    expect(shownPath).toBe("/documents");
  });

  // Spec: IM-DOCUMENTS, 16 Nov ("the navigation keeps its proportions while a search runs"), with the contract of
  // 21 Dec ("nothing stale can be acted on"): a second query over shown results keeps their rows in place, out of
  // reach until its own answer is in; that answer's rows open.
  it("keeps its search rows in place but out of reach while a second query loads", async () => {
    const engine = { engine: "sqlite_fts5", features: [] };
    const answer = { corpusVersions: [], engine, cleared: false, total: 1, nextOffset: null, index: "ready" as const };
    let second: (found: typeof answer & { hits: (typeof LETTER_HIT)[] }) => void = () => undefined;
    vi.mocked(searchApi.searchCorpora).mockResolvedValueOnce({ ...answer, hits: [LETTER_HIT] })
      .mockReturnValueOnce(new Promise((resolve) => { second = resolve; }));
    await render();
    await search("charter");
    await search("charters");
    const links = () => [...host.querySelectorAll<HTMLAnchorElement>("li a")];
    const row = () => links().find((link) => link.textContent.includes("charter"));
    // The old link itself, still there and out of reach: a vanished row would not do.
    const first = row();
    const kept = [first?.getAttribute("href")?.includes("letters-1@d1"), first?.closest("[inert]") != null];
    expect(kept).toEqual([true, true]);
    const later = { ...LETTER_HIT, document: { documentId: "letters-2", version: "d2" } };
    await act(async () => { second({ ...answer, hits: [later] }); await Promise.resolve(); });
    expect(row()?.closest("[inert]")).toBeNull();
    await act(async () => { row()?.click(); await Promise.resolve(); });
    expect(workspaceOpen.mock.lastCall).toEqual(["/documents/letters-2@d2", { placement: "content" }]);
  });

  // Spec: Johannes, 2 Nov ("we can do better for user focus") with the shot critique (C1): while the
  // field holds a query, the corpora's lists step aside, so nothing but the results is there to pick;
  // cleared, the lists are back as they were. Previous, random and next stay at the top.
  it("sets the corpora's lists aside while the field holds a query", async () => {
    vi.mocked(searchApi.searchCorpora).mockResolvedValue({ corpusVersions: [], engine: { engine: "sqlite_fts5", features: [] }, cleared: false, total: 0, nextOffset: null, index: "ready", hits: [] });
    await render();
    const lists = () => [...host.querySelectorAll<HTMLElement>("section[aria-label]")];
    expect(lists().every((section) => section.closest("[hidden]") === null)).toBe(true);
    const field = host.querySelector<HTMLInputElement>("input[type=search]");
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, "charter");
      field?.dispatchEvent(new Event("input", { bubbles: true }));
      await Promise.resolve();
    });
    expect(lists()).toHaveLength(2);
    expect(lists().every((section) => section.closest("[hidden]") !== null)).toBe(true);
    expect([...host.querySelectorAll("button")].some((button) => button.textContent === "Random")).toBe(true);
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, "  ");
      field?.dispatchEvent(new Event("input", { bubbles: true }));
      await Promise.resolve();
    });
    expect(lists().every((section) => section.closest("[hidden]") === null)).toBe(true);
  });

  // Spec: F135 (Johannes, 2 Nov: "the two search fields should be one combined smart search field"):
  // keys, references and text go in one field; no second field opens documents by reference.
  it("has one field for keys, references and text", async () => {
    await render();
    expect(host.querySelectorAll("input:not([type=checkbox]):not([type=radio])")).toHaveLength(1);
    expect(host.querySelectorAll("form")).toHaveLength(0);
  });

  // Spec: F137 (Johannes, 2 Nov: the card "takes too much space"; meta information "collapsed under a
  // small arrow right of the name of the corpus"): the card shows the corpus's name and the arrow; its
  // latest version, document count and the lists' order are behind it, the order with its label whole.
  it("folds a corpus's version, count and order behind the small arrow beside its name", async () => {
    await render();
    const letters = corpusSection("Fictional letters");
    const arrow = letters?.querySelector<HTMLButtonElement>("button[aria-expanded]");
    expect(arrow?.getAttribute("aria-expanded")).toBe("false");
    expect(arrow?.previousElementSibling?.textContent).toBe("Fictional letters");
    expect(letters?.textContent).not.toContain("Latest version");
    expect(letters?.textContent).not.toContain("1 document");
    expect(letters?.querySelector("select")).toBeNull();

    await unfoldCorpus("Fictional letters");
    expect(arrow?.getAttribute("aria-expanded")).toBe("true");
    expect(letters?.textContent).toContain("Latest version");
    expect(letters?.textContent).toContain("1 document");
    const order = letters?.querySelector<HTMLSelectElement>("select");
    expect(order?.labels[0]?.textContent).toBe("Order");
    expect(order?.labels[0]?.classList.contains("sr-only")).toBe(false);
    // The other corpus stays folded.
    expect(corpusSection("Fictional plays")?.querySelector("select")).toBeNull();
  });

  // Spec: F20 with WA-12: the search follows the sidebar's corpora, also one an import in the other pane just made.
  it("searches a corpus the other pane just imported", async () => {
    vi.mocked(searchApi.searchCorpora).mockResolvedValue({ corpusVersions: [], engine: { engine: "sqlite_fts5", features: [] }, cleared: false, total: 0, nextOffset: null, index: "ready", hits: [] });
    window.localStorage.setItem("dmw.hiddenCorpora.project", JSON.stringify(["letters", "plays"]));
    await render();
    vi.mocked(corporaApi.listCorpora).mockResolvedValueOnce([corpusOf("letters", "Fictional letters"), corpusOf("plays", "Fictional plays"), corpusOf("charters", "Fictional charters")]);
    await act(async () => { window.dispatchEvent(new StorageEvent("storage", { key: "dmw.corporaChanged.project" })); await Promise.resolve(); });
    const field = host.querySelector<HTMLInputElement>("input[type=search]");
    vi.useFakeTimers();
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, "charter");
      field?.dispatchEvent(new Event("input", { bubbles: true }));
      await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
    });
    expect(vi.mocked(searchApi.searchCorpora).mock.lastCall?.[1]).toMatchObject({ scope: { corpusIds: ["charters"] } });
  });

  // Spec: F136 (Johannes, 2 Nov: "the short form and long form toggle for viewing the numbers of any
  // corpus by any different styles that might be defined at import"; v1 showed "3/134" for 10300134): a
  // corpus that declares a short form offers it behind its card's arrow; chosen, the listed keys and the
  // search's hits show in that form, as the server writes it, and the choice stays. A corpus without a
  // short form offers no such choice.
  it("shows keys in their corpus's short form once chosen, in the lists and the hits, and keeps the choice", async () => {
    vi.mocked(searchApi.searchCorpora).mockResolvedValue({ corpusVersions: [LETTER_HIT.corpusVersion], engine: { engine: "sqlite_fts5", features: [] }, cleared: false, total: 0, nextOffset: null, index: "ready", hits: [LETTER_HIT] });
    await render();
    await unfoldCorpus("Fictional plays");
    expect(corpusSection("Fictional plays")?.querySelector("input[type=checkbox]")).toBeNull();
    await unfoldCorpus("Fictional letters");
    const short = corpusSection("Fictional letters")?.querySelector<HTMLInputElement>("input[type=checkbox]");
    expect(short?.labels?.[0]?.textContent).toBe("Short form");
    expect(corpusSection("Fictional letters")?.querySelector("nav")?.textContent).toContain("letters 1");
    await act(async () => { short?.click(); await Promise.resolve(); });
    expect(corpusSection("Fictional letters")?.querySelector("nav")?.textContent).toContain("L/1");
    expect(corpusSection("Fictional letters")?.querySelector("nav")?.textContent).not.toContain("letters 1");
    expect(corpusSection("Fictional plays")?.querySelector("nav")?.textContent).toContain("plays 1");
    await search("charter");
    const hitKeys = [...host.querySelectorAll<HTMLAnchorElement>("li a")].filter((link) => link.textContent.includes("charter")).map((link) => link.firstElementChild?.textContent);
    expect(hitKeys).toEqual(["L/1"]);

    act(() => { root.unmount(); });
    root = createRoot(host);
    await render();
    expect(corpusSection("Fictional letters")?.querySelector("nav")?.textContent).toContain("L/1");
  });

  // Spec: F141 with F88: the lists follow the search's filter, its kind of segment included, so a label
  // limited to the head keeps the same documents in the list as in the search.
  it("asks for the lists with the search's kind of segment", async () => {
    await render();
    const filter = [...host.querySelectorAll("button")].find((button) => button.textContent.startsWith("Filter"));
    await act(async () => { filter?.click(); await Promise.resolve(); });
    const scope = host.querySelector<HTMLSelectElement>("select[data-filter=segment]");
    await act(async () => {
      if (scope !== null) { scope.value = "head"; scope.dispatchEvent(new Event("change", { bubbles: true })); }
      await Promise.resolve();
    });
    const asked = vi.mocked(sourcesApi.listSourceDocuments).mock.calls.filter(([query]) => query.segmentType === "head");
    expect(asked.map(([query]) => query.corpusVersion.collectionId).sort()).toEqual(["letters", "plays"]);
  });
});

const LETTER_HIT = {
  corpusVersion: { collectionId: "letters", commit: "v1" }, document: { documentId: "letters-1", version: "d1" }, segmentPath: null,
  documentKey: "letters 1", shortKey: "L/1", snippet: { text: "a charter", matches: [[2, 9] as const] }, unitPath: null, context: null, contextPath: null, attached: [], byKey: false,
};
async function search(text: string) {
  const field = host.querySelector<HTMLInputElement>("input[type=search]");
  vi.useFakeTimers();
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, text);
    field?.dispatchEvent(new Event("input", { bubbles: true }));
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
  });
}
