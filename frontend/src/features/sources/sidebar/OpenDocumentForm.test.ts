// @vitest-environment happy-dom
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { searchCorpora, type CorpusSearchHit } from "../../../api/content/searchApi";
import { UiErrorException } from "../../../errors/uiError";
import OpenDocumentForm from "./OpenDocumentForm";

vi.mock("../../../api/content/searchApi", async (original) => ({ ...await original(), searchCorpora: vi.fn() }));

const BLOB = "b".repeat(40);
const ENTRY = "01a18493-50f0-74d0-babc-ae9d8bf1d34e";
const hit = (byKey: boolean): CorpusSearchHit => ({
  corpusVersion: { collectionId: "register", commit: "c".repeat(40) }, document: { documentId: ENTRY, version: BLOB },
  segmentPath: null, documentKey: "10300058", snippet: "", attached: [], byKey,
});
let host: HTMLDivElement;
let root: Root;
let shown = "";

function Probe() {
  const location = useLocation();
  useEffect(() => { shown = `${location.pathname}${location.hash}`; }, [location.pathname, location.hash]);
  return null;
}

async function open(written: string) {
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: ["/documents"] }, createElement(OpenDocumentForm, { projectId: "project" }), createElement(Probe)));
    await Promise.resolve();
  });
  const field = host.querySelector("input");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, written);
    field?.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    host.querySelector("form")?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await Promise.resolve(); await Promise.resolve();
  });
}

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  shown = "";
});
afterEach(() => { act(() => { root.unmount(); }); host.remove(); });

// Spec: TR-B4-03 with Johannes's "switch seemless between 10300058 and 3/58": the reference field
// takes a document's key as the list shows it, in full or short, with a version and a segment, and
// opens the document the one search names by that key.
it("opens a document by its short key, spaced as people write it, and by its full key with a version and a segment", async () => {
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [], engine: { engine: "mongodb_search", features: [] }, hits: [hit(true)] });
  await open("3 / 58");
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1].query).toBe("3 / 58");
  expect(shown).toBe(`/documents/${ENTRY}`);

  vi.mocked(searchCorpora).mockResolvedValueOnce({ corpusVersions: [], engine: { engine: "mongodb_search", features: [] }, hits: [] });
  await open(`10300058@${"d".repeat(40)}#head`);
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1].query).toBe("10300058");
  expect(shown).toBe(`/documents/${ENTRY}@${"d".repeat(40)}#head`);

  // Sol S5: a spaced short key keeps its suffixes.
  vi.mocked(searchCorpora).mockResolvedValueOnce({ corpusVersions: [], engine: { engine: "mongodb_search", features: [] }, hits: [] });
  await open(`3 / 58 @${"d".repeat(40)}#head`);
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1].query).toBe("3 / 58");
  expect(shown).toBe(`/documents/${ENTRY}@${"d".repeat(40)}#head`);
});

// Spec: what no corpus has as a key opens as a reference, which the server checks.
it("opens what isn't a key as a reference", async () => {
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [], engine: { engine: "mongodb_search", features: [] }, hits: [hit(false)] });
  await open(`${ENTRY}@${BLOB}`);
  expect(shown).toContain(`${ENTRY}@${BLOB}`);
  await open("10399999");
  expect(shown).toContain("10399999");
});

// Spec: Sol R3-1: a key may itself hold "#" or "@"; the whole input is looked up as a key first.
it("opens a document whose key holds a # as that document, not as a segment of another", async () => {
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [], engine: { engine: "mongodb_search", features: [] }, hits: [{ ...hit(true), documentKey: "Letter#head" }] });
  await open("Letter#head");
  expect(vi.mocked(searchCorpora).mock.calls.at(-1)?.[1].query).toBe("Letter#head");
  expect(shown).toBe(`/documents/${ENTRY}`);
});

// Spec: Sol N1: in light mode the text search refuses "Letter~1#head" as fuzzy syntax; that is no
// key, so the key part before the "#" is still looked up.
it("looks up the key part when the whole input is refused as search syntax", async () => {
  vi.mocked(searchCorpora)
    .mockRejectedValueOnce(new UiErrorException({ kind: "problem", problem: {
      type: "urn:dmw:error:invalid_value", title: "", status: 422, detail: "", instance: "/", code: "invalid_value", requestId: "",
      details: { field: "query", search_feature: "fuzzy", search_engine: "sqlite_fts5" },
    } }))
    .mockResolvedValueOnce({ corpusVersions: [], engine: { engine: "sqlite_fts5", features: [] }, hits: [{ ...hit(true), documentKey: "Letter~1" }] });
  await open("Letter~1#head");
  expect(vi.mocked(searchCorpora).mock.calls.at(-1)?.[1].query).toBe("Letter~1");
  expect(shown).toBe(`/documents/${ENTRY}#head`);
});

// Spec: Sol N2: a query too long to look up proves no key miss, so nothing opens and the field says why.
it("opens nothing when the whole input is too long to look up", async () => {
  vi.mocked(searchCorpora).mockClear();
  vi.mocked(searchCorpora).mockRejectedValueOnce(new UiErrorException({ kind: "problem", problem: {
    type: "urn:dmw:error:invalid_value", title: "", status: 422, detail: "", instance: "/", code: "invalid_value", requestId: "",
    details: { field: "query", setting: "content.maximum_search_query_characters", maximum_characters: 6 },
  } }));
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  await open("Letter#head");
  expect(vi.mocked(searchCorpora).mock.calls.map(([, request]) => request.query)).toEqual(["Letter#head"]);
  expect(shown).toBe("/documents");
});
