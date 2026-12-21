// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { listCorpora } from "../../../api/content/corporaApi";
import { readSearchEngine, searchCorpora, type CorpusSearchHit } from "../../../api/content/searchApi";
import { findLatestDocumentVersion, readSourceDocument } from "../../../api/content/sourcesApi";
import { UiErrorException, type UiError } from "../../../errors/uiError";
import { TYPING_PAUSE_MILLISECONDS } from "../../../shared/loading/afterTypingPause";
import { appPaths } from "../../../shared/routing/appPaths";
import CorpusSearch, { type CorpusHitAction } from "./CorpusSearch";

vi.mock("../../../api/content/corporaApi", () => ({ listCorpora: vi.fn() }));
vi.mock("../../../api/content/sourcesApi", () => ({ findLatestDocumentVersion: vi.fn(), readSourceDocument: vi.fn() }));
const workspaceOpen = vi.hoisted(() => vi.fn());
vi.mock("../../../shell/workspace/useWorkspace", () => ({ useWorkspace: () => ({ open: workspaceOpen, addressOf: (route: string) => route }) }));
vi.mock("../../../api/content/searchApi", async (original) => ({ ...await original(), readSearchEngine: vi.fn(), searchCorpora: vi.fn() }));

const LIGHT_MODE_HELP = "Fuzzy words need the full search. This installation runs the light search";
const COMMIT = "c".repeat(40);
const ENTRY = "01a18493-50f0-74d0-babc-ae9d8bf1d34e";
const BLOB = "b".repeat(40);
const VERSION = "d".repeat(40);
const corpus = (corpusId: string, name: string) => ({ corpusId, name, latestVersion: { collectionId: corpusId, commit: COMMIT }, segmentation: {}, segmentTypes: [], unitTypes: [], writesShortKeys: false, segmentLabels: {} });
/** As the Documents sidebar opens what the search names. */
const OPEN: CorpusHitAction = { kind: "open", routeOf: (address) => appPaths.sourceDocument(address.document, address.segmentPath), placement: "beside" };
const keyHit = (documentKey: string, documentId = ENTRY): CorpusSearchHit => ({
  corpusVersion: { collectionId: "letters", commit: COMMIT }, document: { documentId, version: BLOB },
  segmentPath: null, documentKey, shortKey: null, snippet: { text: "", matches: [] }, unitPath: null, context: null, contextPath: null, attached: [], byKey: true,
});
const problem = (code: string, details: Record<string, unknown>): UiError => ({ kind: "problem", problem: {
  type: `urn:dmw:error:${code}`, title: "", status: 422, detail: "", instance: "/", code, requestId: "", details,
} });
/** The one search, answering as the server does: the documents whose key the whole query is. */
const searchWithKeys = (keys: Readonly<Record<string, CorpusSearchHit>>) => {
  vi.mocked(searchCorpora).mockImplementation((_project, request) => {
    const hit = keys[request.query];
    return Promise.resolve({ corpusVersions: [], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: false, total: 0, nextOffset: null, index: "ready", hits: hit === undefined ? [] : [hit] });
  });
};
let host: HTMLDivElement;
let root: Root;
const onSelectHit = vi.fn();

async function render(engine: string, features: readonly string[], hitAction: CorpusHitAction = { kind: "pick", onPick: onSelectHit }) {
  vi.mocked(readSearchEngine).mockResolvedValue({ engine, features });
  await act(async () => { await Promise.resolve(); root.render(createElement(MemoryRouter, null, createElement(CorpusSearch, { projectId: "project", hitAction }))); });
}
function queryField(): HTMLInputElement {
  const control = host.querySelector("input[type=search]");
  if (!(control instanceof HTMLInputElement)) throw new Error("Missing query field");
  return control;
}
async function type(value: string, { pause = true } = {}) {
  const control = queryField();
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(control, value);
    control.dispatchEvent(new Event("input", { bubbles: true }));
    if (pause) await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
  });
}
async function pressEnter() {
  await act(async () => { queryField().dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true })); await Promise.resolve(); });
}
const rowLinks = () => [...host.querySelectorAll<HTMLAnchorElement>("li a")];
const queriesSearched = () => vi.mocked(searchCorpora).mock.calls.map(([, request]) => request.query);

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

// The syntax help is a hover hint at the search field (#191); its text is the mark's description.
const syntaxHelp = () => {
  const described = host.querySelector("button[aria-label*='How to search']")?.getAttribute("aria-describedby");
  return described == null ? undefined : host.querySelector(`[id="${described}"]`)?.textContent;
};

it("says ahead of time that light mode has no fuzzy words, and only there", async () => {
  await render("sqlite_fts5", []);
  expect(syntaxHelp()).toContain(LIGHT_MODE_HELP);
  await act(async () => { await Promise.resolve(); root.render(createElement("div")); });
  await render("mongodb_search", ["fuzzy"]);
  expect(syntaxHelp()).toContain("word~1");
  expect(syntaxHelp()).not.toContain(LIGHT_MODE_HELP);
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

// Spec: F20 (search the corpora ticked) and the shot critique of 2 Nov (C2, rule.mem-less-is-more-ui: no
// repeated text): a hit names its corpus only while the search covers several; over one corpus the
// name would repeat on every hit.
it("searches the ticked corpora, names a hit's corpus only while several are searched, and hands it to the host", async () => {
  const hit = { corpusVersion: { collectionId: "letters", commit: COMMIT }, document: { documentId: "doc-1", version: "b".repeat(40) }, segmentPath: "part.1", documentKey: "Letter 1", shortKey: null, snippet: { text: "the charter", matches: [[4, 11] as const] }, unitPath: null, context: null, contextPath: null, attached: [], byKey: false };
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [hit.corpusVersion], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: false, total: 0, nextOffset: null, index: "ready", hits: [hit] });
  await render("mongodb_search", ["fuzzy"]);
  await type("charter");
  expect([...host.querySelectorAll("li button")][0]?.textContent).toContain("Fictional letters");
  const charters = [...host.querySelectorAll("label")].find((label) => label.textContent === "Fictional charters")?.querySelector("input");
  await act(async () => { await Promise.resolve(); charters?.click(); });
  await act(async () => { await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS); });
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1]).toMatchObject({ query: "charter", scope: { corpusIds: ["letters"], versions: [] } });
  const row = [...host.querySelectorAll("li button")][0];
  expect(row?.textContent).not.toContain("Fictional letters");
  expect(row?.querySelector("mark")?.textContent).toBe("charter");
  await act(async () => { await Promise.resolve(); (row as HTMLButtonElement | undefined)?.click(); });
  expect(onSelectHit).toHaveBeenCalledWith(hit, true);
});

// Spec: FR-MODEL-9 ("Experts select 1–N entries as one subject") with PRV-176: a host that holds its picks gets tick
// rows, ticked as it holds them; ticking names the tick's new state, and the results and the query stay.
it("shows a host's picks as ticks and names each tick's new state", async () => {
  const hits = ["Letter 1", "Letter 2"].map((key, index) => ({ ...keyHit(key, `doc-${index}`), byKey: false }));
  const engine = { engine: "mongodb_search", features: ["fuzzy"] };
  const found = { corpusVersions: [], engine, cleared: false, total: 2, nextOffset: null, hits };
  vi.mocked(searchCorpora).mockResolvedValue({ ...found, index: "ready" });
  const onPick = vi.fn();
  await render("mongodb_search", ["fuzzy"], { kind: "pick", onPick, picked: (hit) => hit.documentKey === "Letter 2" });
  await type("letter");
  const boxes = [...host.querySelectorAll<HTMLInputElement>('li input[type="checkbox"]')];
  expect(boxes.map((box) => box.checked)).toEqual([false, true]);
  await act(async () => { boxes[0]?.click(); boxes[1]?.click(); await Promise.resolve(); });
  expect(onPick.mock.calls).toEqual([[hits[0], true], [hits[1], false]]);
  expect(queryField().value).toBe("letter");
  expect(host.querySelectorAll('li input[type="checkbox"]')).toHaveLength(2);
});

// Spec: IM-DOCUMENTS, 16 Nov ("the navigation keeps its proportions while a search runs"), with the orchestrator's
// contract of 21 Dec ("while the shared search reloads, the page keeps its place and nothing stale can be acted on").
type Answer = Awaited<ReturnType<typeof searchCorpora>>;
const answerOf = (hits: CorpusSearchHit[], more: Partial<Answer> = {}): Answer => ({
  corpusVersions: [], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: false,
  total: hits.length, nextOffset: null, index: "ready", hits, ...more,
});
/** An answer that comes only when the test says so. */
function held() {
  let answer: (found: Answer) => void = () => undefined;
  const promise = new Promise<Answer>((resolve) => { answer = resolve; });
  return { promise, answer: (found: Answer) => act(async () => { answer(found); await Promise.resolve(); }) };
}
const documentHit = (index: number) => ({ ...keyHit(`Letter ${index}`, `doc-${index}`), byKey: false });
const inert = (element: Element | undefined) => element?.closest("[inert]") != null;
const searching = () => host.textContent.includes("Searching…");
const searchingLines = () => host.textContent.split("Searching…").length - 1;

it("keeps the last answer's rows in place but out of reach while another search loads", async () => {
  const next = held();
  vi.mocked(searchCorpora).mockResolvedValueOnce(answerOf([documentHit(1)])).mockReturnValueOnce(next.promise);
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("letter");
  expect([rowLinks().length, inert(rowLinks()[0]), searching()]).toEqual([1, false, false]);
  await type("letters");
  expect([rowLinks().length, inert(rowLinks()[0]), searching()]).toEqual([1, true, true]);
  await next.answer(answerOf([documentHit(2)]));
  expect([rowLinks().length, inert(rowLinks()[0]), searching()]).toEqual([1, false, false]);
  expect(rowLinks()[0]?.getAttribute("href")).toContain("doc-2");
});

// "Show more" asks the same search: its rows stay live, each once, and the next page loads where the button was
// (review of 21 Dec, finding 2: the first page was listed twice while the next one loaded).
it("keeps the rows live and listed once while the next page loads", async () => {
  const second = held();
  const first = Array.from({ length: 20 }, (_, index) => documentHit(index));
  vi.mocked(searchCorpora).mockResolvedValueOnce(answerOf(first, { total: 21, nextOffset: 20 }))
    .mockReturnValueOnce(second.promise);
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("letter");
  const more = () => [...host.querySelectorAll("button")].find((button) => button.textContent === "Show more");
  await act(async () => { more()?.click(); await Promise.resolve(); });
  const hrefs = () => new Set(rowLinks().map((link) => link.getAttribute("href")));
  expect([rowLinks().length, hrefs().size, inert(rowLinks()[0]), searchingLines()]).toEqual([20, 20, false, 1]);
  expect(more()).toBeUndefined();
  await second.answer(answerOf([documentHit(20)], { total: 21 }));
  expect([rowLinks().length, hrefs().size, searching()]).toEqual([21, 21, false]);
});

// An answer applies only to the state it was started for (review of 22 Dec, finding 1): the last answer to an older
// search, arriving in the render where the next search starts, stays out of reach under it and drives no refresh;
// a second page of the older search arriving so is not mixed into the next one either.
it("keeps a late answer to an older search out of reach under the next one", async () => {
  const late = held();
  const next = held();
  vi.mocked(searchCorpora).mockReturnValueOnce(late.promise).mockReturnValueOnce(next.promise);
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("letter");
  await type("letters", { pause: false });
  await act(async () => {
    await late.answer(answerOf([documentHit(1)], { index: "preparing" }));
    await Promise.resolve();
    vi.advanceTimersByTime(TYPING_PAUSE_MILLISECONDS);
  });
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  expect(queriesSearched()).toEqual(["letter", "letters"]);
  expect([rowLinks().filter((link) => !inert(link)).length, searchingLines()]).toEqual([0, 1]);
  await next.answer(answerOf([documentHit(2)]));
  expect([rowLinks().length, inert(rowLinks()[0]), rowLinks()[0]?.getAttribute("href")?.includes("doc-2")])
    .toEqual([1, false, true]);
});

it("keeps a late second page of an older search out of reach and apart from the next one", async () => {
  const page = held();
  const next = held();
  const first = Array.from({ length: 20 }, (_, index) => documentHit(index));
  vi.mocked(searchCorpora).mockResolvedValueOnce(answerOf(first, { total: 41, nextOffset: 20 }))
    .mockReturnValueOnce(page.promise).mockReturnValueOnce(next.promise);
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("letter");
  const more = [...host.querySelectorAll("button")].find((button) => button.textContent === "Show more");
  await act(async () => { more?.click(); await Promise.resolve(); });
  await type("letters", { pause: false });
  await act(async () => {
    await page.answer(answerOf([documentHit(20)], { total: 41, nextOffset: 40 }));
    await Promise.resolve();
    vi.advanceTimersByTime(TYPING_PAUSE_MILLISECONDS);
  });
  expect(vi.mocked(searchCorpora).mock.calls.map(([, request]) => [request.query, request.offset])).toEqual([
    ["letter", 0], ["letter", 20], ["letters", 0],
  ]);
  expect([rowLinks().filter((link) => !inert(link)).length, searchingLines()]).toEqual([0, 1]);
  await next.answer(answerOf([documentHit(40)]));
  expect(rowLinks().map((link) => link.getAttribute("href")?.includes("doc-40"))).toEqual([true]);
});

// A failed or refused search keeps nothing, so the answer before it never comes back (review, finding 4).
it("shows no older answer after a refused search", async () => {
  const third = held();
  const refusal = problem("invalid_value", { field: "query", search_feature: "fuzzy", search_engine: "sqlite_fts5" });
  vi.mocked(searchCorpora).mockResolvedValueOnce(answerOf([documentHit(1)]))
    .mockRejectedValueOnce(new UiErrorException(refusal)).mockReturnValueOnce(third.promise);
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("letter");
  await type("letter~1");
  expect(rowLinks()).toHaveLength(0);
  await type("letters");
  expect([rowLinks().length, searching()]).toEqual([0, true]);
});

// The same search asked again while its index is prepared (SG-8) is not another search: its rows stay live.
it("keeps the rows live while the search asks again for an index being prepared", async () => {
  const again = held();
  vi.mocked(searchCorpora).mockResolvedValueOnce(answerOf([documentHit(1)], { index: "preparing" }))
    .mockReturnValueOnce(again.promise);
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("letter");
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  expect(vi.mocked(searchCorpora)).toHaveBeenCalledTimes(2);
  expect([rowLinks().length, inert(rowLinks()[0])]).toEqual([1, false]);
});

// Spec: F140 (Johannes, 2 Nov: "it should NOT open the head only"; "always open in new tab when you
// click on the result and as full document"; the split icon's behaviour "should be the default"): a
// plain click opens the whole document beside, as a new tab there, so the results stay in view. A hit
// is still a link, so Ctrl+click and a middle click open it in a new tab here (F90 Q2), and "Open in
// new tab" stays for those who don't know the keys; the split icon would repeat the plain click.
it("opens a hit's whole document beside on a plain click, and offers a new tab here", async () => {
  const hit = { corpusVersion: { collectionId: "letters", commit: COMMIT }, document: { documentId: "doc-1", version: BLOB }, segmentPath: "head", documentKey: "Letter 1", shortKey: null, snippet: { text: "the charter", matches: [[4, 11] as const] }, unitPath: null, context: null, contextPath: null, attached: [], byKey: false };
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [hit.corpusVersion], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: false, total: 0, nextOffset: null, index: "ready", hits: [hit] });
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("charter");
  const whole = `/documents/doc-1@${BLOB}`;
  expect(rowLinks()[0]?.getAttribute("href")).toBe(whole);
  await act(async () => { rowLinks()[0]?.click(); await Promise.resolve(); });
  expect(workspaceOpen.mock.calls).toEqual([[whole, { placement: "beside" }]]);
  expect(host.querySelector('li button[aria-label="Open beside"]')).toBeNull();
  await act(async () => { host.querySelector<HTMLButtonElement>('li button[aria-label="Open in new tab"]')?.click(); await Promise.resolve(); });
  expect(workspaceOpen.mock.lastCall).toEqual([whole, { placement: "newTab" }]);
});

// Spec: Johannes, 26 Nov 13:28 ("search for for example 1/234/5 for the subentries"): a hit the query
// cites at one part, in its corpus's citation form, opens that part; its best segment alone never does
// (the test above). The server gives the cited part as the hit's unit (#218), what every hit opens.
it("opens the part a citation names, as the hit's unit", async () => {
  const cited = { corpusVersion: { collectionId: "letters", commit: COMMIT }, document: { documentId: "doc-1", version: BLOB }, segmentPath: "subentry.1", documentKey: "Letter 1", shortKey: null, snippet: { text: "1. Asks", matches: [] }, unitPath: "subentry.1", context: null, contextPath: null, attached: [], byKey: true };
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [cited.corpusVersion], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: false, total: 1, nextOffset: null, index: "ready", hits: [cited] });
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("L/1/1");
  expect(rowLinks()[0]?.getAttribute("href")).toBe(appPaths.sourceDocument(cited.document, "subentry.1"));
});

// Spec: F135 (Johannes, 2 Nov: "one combined smart search field"): the field opens what it names, as an
// address bar does: Enter opens the first row beside, the document whose key it is first. Enter
// before the search has answered opens the answer to what was typed, never a row of an older query.
it("opens the first row on Enter, also when Enter comes before the search has answered", async () => {
  searchWithKeys({ "1030": keyHit("1030", "older-query"), "10300058": keyHit("10300058") });
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("1030");
  await type("10300058", { pause: false });
  await pressEnter();
  expect(workspaceOpen).not.toHaveBeenCalled();
  await act(async () => { await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS); });
  expect(workspaceOpen.mock.calls).toEqual([[`/documents/${ENTRY}@${BLOB}`, { placement: "beside" }]]);
  await pressEnter();
  expect(workspaceOpen).toHaveBeenCalledTimes(2);
});

// Spec: F135 with TR-B4-03 (Johannes: "switch seemless between 10300058 and 3/58"), carried over from
// the reference field it replaces: a key as the list shows it, in full or short and spaced as people
// write it, followed by a version or a segment, names that part of its document. The field shows that
// document as its one row, by its key, and opens it there; it runs no text search for it.
it("names a version and a segment of a document by its key, in full or short", async () => {
  searchWithKeys({ "10300058": keyHit("10300058"), "3 / 58": keyHit("10300058") });
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type(`10300058@${VERSION}#head`);
  expect(rowLinks().map((link) => link.getAttribute("href"))).toEqual([`/documents/${ENTRY}@${VERSION}#head`]);
  expect(rowLinks()[0]?.textContent).toContain("10300058");
  expect(queriesSearched()).toEqual([`10300058@${VERSION}#head`, "10300058"]);
  expect(vi.mocked(searchCorpora).mock.calls.every(([, request]) => request.limit === 1)).toBe(true);

  // Sol S5: a spaced short key keeps its suffixes.
  await type("3 / 58 #head");
  expect(rowLinks().map((link) => link.getAttribute("href"))).toEqual([`/documents/${ENTRY}#head`]);
  await pressEnter();
  expect(workspaceOpen.mock.lastCall).toEqual([`/documents/${ENTRY}#head`, { placement: "beside" }]);
});

// Spec: F135: a reference, ID@version with or without #segment, names its document once it is read;
// the row shows the document's key, never its ID or version (P-F). Text that names no document, such
// as an address of mail, is searched as text.
it("names a document by its reference, shown by its key, and searches text that names none", async () => {
  searchWithKeys({});
  vi.mocked(readSourceDocument).mockImplementation((reference) => reference.documentId === ENTRY
    ? Promise.resolve({ ref: reference, corpusId: "letters", key: "Letter 7", metadata: {}, fullText: "", unitContexts: new Map(), tree: { segmentType: "entry", path: "", start: 0, end: 0, context: null, children: [] }, segments: [] })
    : Promise.reject(new UiErrorException(problem("resource_not_found", { resource_kind: "document_version" }))));
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type(`${ENTRY}@${VERSION}#head`);
  expect(rowLinks().map((link) => link.getAttribute("href"))).toEqual([`/documents/${ENTRY}@${VERSION}#head`]);
  expect(rowLinks()[0]?.textContent).toContain("Letter 7");
  expect(rowLinks()[0]?.textContent).not.toContain(ENTRY);

  vi.mocked(findLatestDocumentVersion).mockResolvedValue({ documentId: ENTRY, version: VERSION });
  await type(`${ENTRY}#head`);
  expect(rowLinks().map((link) => link.getAttribute("href"))).toEqual([`/documents/${ENTRY}#head`]);

  await type("pope@rome.example");
  expect(rowLinks()).toEqual([]);
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1]).toMatchObject({ query: "pope@rome.example", limit: 20 });
  expect(host.textContent).toContain("Nothing found.");
});

// Spec: Sol R3-1: a key may itself hold "#" or "@"; the whole text is looked up as a key first.
it("names a document whose key holds a # as that document, not as a segment of another", async () => {
  searchWithKeys({ "Letter#head": keyHit("Letter#head") });
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("Letter#head");
  expect(rowLinks().map((link) => link.getAttribute("href"))).toEqual([`/documents/${ENTRY}`]);
  expect(queriesSearched()).toEqual(["Letter#head"]);
});

// Spec: Sol N1: in light mode the search refuses "Letter~1#head" as fuzzy syntax; that is no key, so
// the key part before the "#" is still looked up.
it("looks up the key part when the whole text is refused as search syntax", async () => {
  vi.mocked(searchCorpora)
    .mockRejectedValueOnce(new UiErrorException(problem("invalid_value", { field: "query", search_feature: "fuzzy", search_engine: "sqlite_fts5" })))
    .mockResolvedValueOnce({ corpusVersions: [], engine: { engine: "sqlite_fts5", features: [] }, cleared: false, total: 0, nextOffset: null, index: "ready", hits: [keyHit("Letter~1")] });
  await render("sqlite_fts5", [], OPEN);
  await type("Letter~1#head");
  expect(queriesSearched()).toEqual(["Letter~1#head", "Letter~1"]);
  expect(rowLinks().map((link) => link.getAttribute("href"))).toEqual([`/documents/${ENTRY}#head`]);
});

// Spec: Sol N2: text too long to look up proves no key miss: nothing is named or opened, and the field says why.
it("names nothing when the whole text is too long to look up", async () => {
  vi.mocked(searchCorpora).mockRejectedValueOnce(new UiErrorException(problem("invalid_value", {
    field: "query", setting: "content.maximum_search_query_characters", maximum_characters: 6,
  })));
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("Letter#head");
  expect(queriesSearched()).toEqual(["Letter#head"]);
  expect(rowLinks()).toEqual([]);
  expect(host.querySelector("[role=alert]")).not.toBeNull();
});

// Spec: Simeon's `/clear` (v1 `Drawer.tsx`): the server reads the command and searches nothing; the
// search then clears its own field and settings, as his screen does.
it("clears the field when the server answers the field's /clear", async () => {
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: true, total: 0, nextOffset: null, index: "ready", hits: [] });
  await render("mongodb_search", ["fuzzy"]);
  await type("/clear");
  await act(async () => { await Promise.resolve(); });
  expect(queriesSearched()).toEqual(["/clear"]);
  expect(queryField().value).toBe("");
});

// Spec: Sol r1 R7: a `/clear` answer that arrives after newer typing leaves the field as typed.
it("leaves newer typing alone when a /clear answer arrives late", async () => {
  let answer: (result: Awaited<ReturnType<typeof searchCorpora>>) => void = () => undefined;
  vi.mocked(searchCorpora).mockReturnValueOnce(new Promise((resolve) => { answer = resolve; }));
  await render("mongodb_search", ["fuzzy"]);
  await type("/clear");
  await type("abbess", { pause: false });
  await act(async () => { answer({ corpusVersions: [], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: true, total: 0, nextOffset: null, index: "ready", hits: [] }); await Promise.resolve(); });
  expect(queryField().value).toBe("abbess");
});

// Spec: v1's total (Simeon's search, S-13): the results say how many documents match in all,
// beyond the page shown.
it("says how many documents match in all", async () => {
  const hit = { corpusVersion: { collectionId: "letters", commit: COMMIT }, document: { documentId: "doc-1", version: BLOB }, segmentPath: null, documentKey: "Letter 1", shortKey: null, snippet: { text: "the charter", matches: [[4, 11] as const] }, unitPath: null, context: null, contextPath: null, attached: [], byKey: false };
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [hit.corpusVersion], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: false, total: 41, nextOffset: null, index: "ready", hits: [hit] });
  await render("mongodb_search", ["fuzzy"]);
  await type("charter");
  expect(host.textContent).toContain("41 found");
});

// Spec: SG-8, Johannes 16 Nov ("Hat dann 120 Sekunden gedauert" is not usable): a search whose index
// the server is still preparing says so in plain words, not "Nothing found.", and searches again by
// itself until the server has prepared it.
it("says the search index is being prepared, then shows the hits once it is", async () => {
  const hit = { corpusVersion: { collectionId: "letters", commit: COMMIT }, document: { documentId: "doc-1", version: BLOB }, segmentPath: null, documentKey: "Letter 1", shortKey: null, snippet: { text: "the charter", matches: [[4, 11] as const] }, unitPath: null, context: null, contextPath: null, attached: [], byKey: false };
  vi.mocked(searchCorpora)
    .mockResolvedValueOnce({ corpusVersions: [hit.corpusVersion], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: false, total: 0, nextOffset: null, index: "preparing", hits: [] })
    .mockResolvedValue({ corpusVersions: [hit.corpusVersion], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: false, total: 1, nextOffset: null, index: "ready", hits: [hit] });
  await render("mongodb_search", ["fuzzy"]);
  await type("charter");
  expect(host.textContent).toContain("The search index is being prepared.");
  expect(host.textContent).not.toContain("Nothing found.");
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  expect(queriesSearched()).toEqual(["charter", "charter"]);
  expect(host.textContent).not.toContain("being prepared");
  // With the default "pick" action a row is a button, not a link; the help's list has no buttons.
  expect([...host.querySelectorAll("li button")][0]?.textContent).toContain("Letter 1");
});

// Spec: #218 with F140 and #104: a unit hit (one regest with its head) opens its unit, where a Run
// started from it works on it; "Show more" asks for the next page and keeps the hits shown.
it("opens a unit hit at its unit and shows the next page below the first", async () => {
  const unitHit = (ordinal: number): CorpusSearchHit => ({
    corpusVersion: { collectionId: "letters", commit: COMMIT }, document: { documentId: ENTRY, version: BLOB }, segmentPath: `subentry.${ordinal}`,
    documentKey: "Letter 1", shortKey: null, snippet: { text: `Asks ${ordinal} [sic]`, matches: [[0, 4]] }, unitPath: `subentry.${ordinal}`,
    context: { text: "Hugo", matches: [] }, contextPath: "head", attached: [], byKey: false,
  });
  vi.mocked(searchCorpora).mockImplementation((_project, request) => Promise.resolve({
    corpusVersions: [], engine: { engine: "mongodb_search", features: ["fuzzy"] }, cleared: false, total: 21, nextOffset: request.offset === 0 ? 20 : null, index: "ready",
    hits: request.offset === 0 ? Array.from({ length: 20 }, (_, index) => unitHit(index + 1)) : [unitHit(21)],
  }));
  await render("mongodb_search", ["fuzzy"], OPEN);
  await type("asks");
  expect(rowLinks()[1]?.getAttribute("href")).toContain("subentry.2");
  expect(host.querySelector("li mark")?.textContent).toBe("Asks");
  expect(host.textContent).toContain("Asks 2 [sic]");
  const more = [...host.querySelectorAll("button")].find((button) => button.textContent === "Show more");
  await act(async () => { more?.click(); await Promise.resolve(); await Promise.resolve(); });
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1]).toMatchObject({ offset: 20, limit: 20 });
  expect(rowLinks()).toHaveLength(21);
  expect([...host.querySelectorAll("button")].some((button) => button.textContent === "Show more")).toBe(false);
  // Sol r1 F4: another search starts at its first page.
  await type("seal");
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1]).toMatchObject({ query: "seal", offset: 0 });
});
