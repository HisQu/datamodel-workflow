// @vitest-environment happy-dom
// Spec: knowledge-data.md, "The documents of an open round" and "Who reads and manages what" (C-B3, PRV-184): who holds
// the right to run reading rounds takes a document out, puts it back and adds documents while the round is open; the
// documents nobody reads are folded away; a person goes through their own documents one after another.
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  addRoundDocuments,
  changeRoundPeople,
  putVerdict,
  readReadingRound,
  readRoundDocument,
  type ReadingRound,
} from "../../../api/knowledgeData/readingRoundsApi";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import ReadingRoundDocumentPage from "./ReadingRoundDocumentPage";
import ReadingRoundPage from "./ReadingRoundPage";
import { documentsToGoThrough } from "./roundReading";
import VerdictControl from "./VerdictControl";

const { ticked } = vi.hoisted(() => ({ ticked: vi.fn() }));
vi.mock("../../../api/knowledgeData/readingRoundsApi", async (original) => ({
  ...(await original()),
  addRoundDocuments: vi.fn(() => Promise.resolve()),
  changeRoundPeople: vi.fn(() => Promise.resolve()),
  putVerdict: vi.fn(),
  readReadingRound: vi.fn(),
  readRoundDocument: vi.fn(),
}));
vi.mock("../../../api/access/accessApi", () => ({ listProjectPeople: () => Promise.resolve([]) }));
vi.mock("../../../session/sessionContext", () => ({
  useSession: () => ({ session: { status: "signedIn", session: { account: { userId: "me" } } } }),
}));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: ReactNode }) =>
    createElement("a", { href: route }, children),
  useTabTitle: () => undefined,
}));
vi.mock("../../sources", () => ({ usePartName: (reference: string) => ({ name: reference }) }));
vi.mock("./opening/DocumentsChoice", () => ({ default: () => null }));
vi.mock("./opening/useTickedDocuments", () => ({ useTickedDocuments: ticked }));

// As the server tells "me" of it: how far the reading of a document is, only where they open it.
const round = (readers: readonly (readonly string[])[], more: Partial<ReadingRound> = {}): ReadingRound => ({
  roundId: "r",
  projectId: "p",
  title: "Spring round",
  leads: [],
  annotators: [...new Set(readers.flat())],
  documents: readers.map((read, index) => ({
    number: index + 1,
    document: `doc-${String(index + 1)}`,
    sources: [`run#${String(index + 1)}`],
    assembled: false,
    readers: read,
    part: `doc-${String(index + 1)}`,
    progress:
      more.leads?.includes("me") === true || read.includes("me")
        ? { erased: false, units: { claim: 1 }, judged: new Map() }
        : null,
  })),
  errorTypes: "e@v1",
  commentRequiredFor: [],
  slotTypes: "s@v1",
  open: true,
  blind: true,
  sees: "none",
  mayDelete: false,
  holdsRight: true,
  ...more,
});
const notFound = (reason: string | null) =>
  new UiErrorException({
    kind: "problem",
    problem: {
      type: "",
      title: "",
      status: 404,
      detail: "",
      instance: "",
      code: "resource_not_found",
      requestId: "",
      details: reason === null ? {} : { reason },
    },
  });
const NO_LONGER = "You no longer read this document in the round. What you saved on it is kept.";

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  ticked.mockReturnValue([new Map(), vi.fn()]);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

const settled = (action: () => void) =>
  act(async () => {
    action();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
let mounts = 0;
const shown = (path: string) =>
  settled(() => {
    mounts += 1; // each page is mounted anew, so none keeps what the one before it showed
    const page = createElement(Routes, null, [
      createElement(Route, { key: 1, path: "/:roundId", element: createElement(ReadingRoundPage) }),
      createElement(Route, { key: 2, path: "/:roundId/:item", element: createElement(ReadingRoundDocumentPage) }),
    ]);
    root.render(createElement(MemoryRouter, { key: mounts, initialEntries: [path] }, page));
  });
const overview = (value: ReadingRound) => {
  vi.mocked(readReadingRound).mockResolvedValue(value);
  return shown("/r");
};
const buttons = (name: string) => [...container.querySelectorAll("button")].filter((each) => each.textContent === name);
const press = (name: string) => settled(() => buttons(name)[0]?.click());
const listed = () => [...container.querySelectorAll("ol > li")].map((row) => /doc-\d/.exec(row.textContent)?.[0]);
const linked = () =>
  [...container.querySelectorAll("a")].map((link) => link.textContent).filter((name) => name.startsWith("doc-"));
const FOLD = "1 document nobody reads";

describe("the documents of an open round", () => {
  it("lets who runs rounds take one out and put it back, without leading the round", async () => {
    await overview(round([["ada"], [], ["ada", "bo"]]));
    expect(listed()).toEqual(["doc-1", "doc-3"]);
    await press(FOLD);
    expect(container.textContent).toContain("doc-2");
    expect(linked(), "its verdicts are the leads' to open").not.toContain("doc-2");
    vi.mocked(readReadingRound).mockResolvedValue(round([["ada"], ["ada", "bo"], ["ada", "bo"]]));
    await press("Put back");
    expect(changeRoundPeople).toHaveBeenLastCalledWith("r", [], [["ada"], ["ada", "bo"], ["ada", "bo"]]);
    expect(listed()).toEqual(["doc-1", "doc-2", "doc-3"]);
    await press("Take out");
    expect(changeRoundPeople).toHaveBeenLastCalledWith("r", [], [[], ["ada", "bo"], ["ada", "bo"]]);
  });

  it("takes no further change until the page shows the last one, so none undoes it", async () => {
    await overview(round([["ada"], ["ada"], ["ada"]]));
    let refreshed: (value: ReadingRound) => void = () => undefined;
    vi.mocked(readReadingRound).mockReturnValue(new Promise((resolve) => (refreshed = resolve)));
    await press("Take out");
    const changing = () => ["Take out", "Remove", "Lead it yourself"].flatMap(buttons);
    expect(changing()).toHaveLength(5);
    expect(changing().filter((button) => !button.disabled)).toEqual([]);

    await settled(() => {
      refreshed(round([[], ["ada"], ["ada"]]));
    });
    await press("Take out");
    expect(changeRoundPeople).toHaveBeenLastCalledWith("r", [], [[], [], ["ada"]]);
  });

  it("shows a named lead without the right the folded documents to open, and nothing to change", async () => {
    await overview(round([["ada"], []], { leads: ["me"], sees: "all", holdsRight: false }));
    await press(FOLD);
    expect(linked()).toEqual(["doc-1", "doc-2"]);
    for (const name of ["Take out", "Put back", "Add documents"]) expect(buttons(name)).toEqual([]);
  });

  it("shows a closed round's holder no way to change them", async () => {
    await overview(round([["ada"], []], { open: false }));
    expect(container.textContent).toContain("closed");
    expect(buttons(FOLD)).toHaveLength(1);
    for (const name of ["Take out", "Put back", "Add documents"]) expect(buttons(name)).toEqual([]);
  });

  it("folds nothing away while nobody reads in the round, and says what a reader added gets", async () => {
    await overview(round([[], []]));
    expect(listed()).toEqual(["doc-1", "doc-2"]);
    expect(container.textContent).toContain(
      "Nobody reads in this round. A reader you add below reads all its documents.",
    );
  });

  it("adds the ticked documents, but none the round has with the same result", async () => {
    const result = (source: string, document: string) => ({
      name: document,
      results: [{ source, document, subject: null, kind: "instance_data", state: "proposed" }],
      chosen: new Map(),
      leftOut: new Set(),
    });
    ticked.mockReturnValue([new Map([["a", result("run#9", "doc-1")]]), vi.fn()]);
    await overview(round([["ada"], []]));
    await press("Add documents");
    await settled(() => buttons("Add documents").at(-1)?.click());
    expect(addRoundDocuments).toHaveBeenCalledWith("r", [{ sources: ["run#9"], document: "doc-1" }]);

    vi.mocked(addRoundDocuments).mockClear();
    ticked.mockReturnValue([new Map([["b", result("run#2", "doc-2")]]), vi.fn()]);
    await overview(round([["ada"], []]));
    await press("Add documents");
    expect(container.textContent).toContain("Already in the round with this result: doc-2");
    expect(buttons("Add documents").at(-1)?.disabled).toBe(true);
  });
});

describe("a person's way through a round", () => {
  it("is a reader's own documents and a lead's every document somebody reads, none erased", () => {
    const readers = [["ada"], ["me"], [], ["me", "ada"], ["me"]];
    const lastErased = (value: ReadingRound): ReadingRound => ({
      ...value,
      documents: value.documents.map((each) =>
        each.number === 5 ? { ...each, progress: { erased: true, units: {}, judged: new Map() } } : each,
      ),
    });
    const numbers = (value: ReadingRound) => documentsToGoThrough(lastErased(value), "me").map(({ number }) => number);
    expect(numbers(round(readers))).toEqual([2, 4]);
    expect(numbers(round(readers, { leads: ["me"] }))).toEqual([1, 2, 4]);
  });

  it("goes by the round's numbers where the reader is told of some documents only", async () => {
    // Told of the first and the third of three; the first is judged.
    const told = round([["me"], ["me"]], { sees: "own", holdsRight: false });
    const [first, second] = told.documents;
    if (first === undefined || second === undefined) throw new Error("two documents");
    const judged = { erased: false, units: { claim: 1 }, judged: new Map([["me", { claim: 1 }]]) };
    const documents = [
      { ...first, progress: judged },
      { ...second, number: 3, document: "doc-3", part: "doc-3" },
    ];
    await overview({ ...told, documents });
    expect(listed()).toEqual(["doc-1", "doc-3"]);
    expect(container.textContent, "nothing is folded away for a reader").not.toContain("nobody reads");
    const links = [...container.querySelectorAll("a")].map((link) => link.getAttribute("href"));
    expect(links).toEqual([
      appPaths.readingRoundDocument("r", 3),
      ...[1, 3].map((n) => appPaths.readingRoundDocument("r", n)),
    ]);
  });
});

describe("someone taken off a document they gave something on", () => {
  it("is told so at the document, also where the round itself is gone for them", async () => {
    vi.mocked(readReadingRound).mockRejectedValue(notFound(null));
    vi.mocked(readRoundDocument).mockImplementation(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
      throw notFound("reading_document_no_longer_yours");
    });
    await shown("/r/2");
    await settled(() => undefined);
    expect(container.textContent).toContain(NO_LONGER);
  });

  it("is told so where the round's answer came after they were taken off and the document's before", async () => {
    vi.mocked(readReadingRound).mockResolvedValue(round([["me"]], { sees: "own", holdsRight: false }));
    const before = { verdicts: [], readings: [], readerNumbers: new Map(), applying: new Map(), sent: [], reruns: [] };
    vi.mocked(readRoundDocument)
      .mockResolvedValueOnce({ ...before, parts: new Map(), units: new Map(), instructions: [] })
      .mockRejectedValueOnce(notFound("reading_document_no_longer_yours"));
    await shown("/r/3");
    expect(container.textContent).toContain(NO_LONGER);
  });

  it("is told so when saving, and keeps the comment they typed", async () => {
    vi.mocked(putVerdict).mockRejectedValue(notFound("reading_document_no_longer_yours"));
    const own = { annotator: "me", number: 1, verdict: "refuse" as const, errorType: "c5", comment: "", part: null };
    const props = { round: round([["me"]]), item: 1, number: 1, own, errors: null, offered: ["c5"], onSaved: vi.fn() };
    await settled(() => {
      root.render(createElement(VerdictControl, props));
    });
    await press("Change");
    const field = container.querySelector("textarea");
    await settled(() => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(field, "Belongs elsewhere.");
      field?.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await press("Save");
    expect(container.textContent).toContain(NO_LONGER);
    expect(container.querySelector("textarea")?.value).toBe("Belongs elsewhere.");
  });
});
