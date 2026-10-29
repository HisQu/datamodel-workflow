// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readSourceDocument, type SourceDocument } from "../../../api/content/sourcesApi";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import i18n from "../../../i18n";
import { READ_THROUGH } from "../../sources/document/sourceDocumentCache";
import { SourceDocumentContext } from "../../sources/document/useSourceDocument";
import ABoxView from "./ABoxView";
import EvidenceText from "./EvidenceText";
import { evidenceRanges, groupIndividuals } from "./aboxViewModel";

vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));
vi.mock("../../../shell/workspace", () => ({ useWorkspace: () => ({ open: vi.fn() }) }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: null }) }));
const reference = "fictional@version";
const span = (start: number, end: number) => ({ segment: `${reference}#paragraph.1/words`, segmentIri: "https://example.invalid/segment", start, end, quote: "Ada" });
const statements: InstanceStatement[] = [
  { number: 1, iri: "https://example.invalid/claim/1", note: "", triples: ['<https://example.invalid/Bert> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <https://example.invalid/Person> .'], evidence: [span(11, 15)] },
  { number: 2, iri: "https://example.invalid/claim/2", note: "", triples: ['<https://example.invalid/Ada> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <https://example.invalid/Person> .', '<https://example.invalid/Ada> <https://example.invalid/knows> <https://example.invalid/Bert> .'], evidence: [span(7, 10)] },
  { number: 3, iri: "https://example.invalid/claim/3", note: "", triples: ['<https://example.invalid/Ada> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <https://example.invalid/Scholar> .'], evidence: [span(7, 15)] },
];
const source: SourceDocument = {
  ref: { documentId: "fictional", version: "version" }, corpusId: "fictional-corpus", key: "Fictional people", metadata: {},
  fullText: "Intro \u{1F600}Ada Bert unmodelled.",
  segments: [{ segmentPath: "paragraph.1", segmentType: "paragraph", text: "\u{1F600}Ada Bert unmodelled.", start: 6, end: 26 }],
};
const extraction = { document: reference, instanceStatements: statements, threadId: "fictional-thread", outputEntry: 7 };
const scrollIntoView = vi.fn();
let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(readSourceDocument).mockResolvedValue(source);
  Element.prototype.scrollIntoView = scrollIntoView;
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  vi.clearAllMocks();
});
const render = async () => { await act(async () => { await Promise.resolve(); root.render(createElement(SourceDocumentContext.Provider, { value: READ_THROUGH }, createElement(ABoxView, { extraction }))); }); };
const click = async (element: Element | null | undefined) => {
  expect(element).toBeTruthy();
  await act(async () => { await Promise.resolve(); element?.dispatchEvent(new MouseEvent("click", { bubbles: true })); });
};

describe("one instance-data result", () => {
  it("groups repeated subjects with all classes, orders by evidence and counts claims rather than triples", async () => {
    await render();
    expect(container.textContent).toContain("3 statements \u00b7 2 individuals");
    expect([...container.querySelectorAll("h4")].map((element) => element.textContent)).toEqual(["AdaPersonScholar", "BertPerson"]);
    expect(container.querySelector('[role="tabpanel"]')?.textContent).toContain("Ada knows Bert");
    expect(container.querySelector("details")?.open).toBe(false);
    expect(container.querySelector("pre")?.textContent).toBe(statements.flatMap((statement) => statement.triples).join("\n"));
  });

  it("opens a claim's source, highlights every evidence span and scrolls to the selected claim", async () => {
    await render();
    await click([...container.querySelectorAll("button")].find((button) => button.textContent === "Ada knows Bert"));
    expect(readSourceDocument).toHaveBeenCalledWith({ documentId: "fictional", version: "version" }, expect.any(AbortSignal));
    const panel = container.querySelector('[role="tabpanel"]');
    expect(panel?.textContent).toContain(source.fullText);
    expect([...container.querySelectorAll('mark[data-selected="true"]')].map((mark) => mark.textContent)).toEqual(["Ada"]);
    expect([...container.querySelectorAll("mark")].map((mark) => mark.textContent).join("")).toBe("Ada Bert");
    expect(panel?.querySelector("p.whitespace-pre-wrap")?.textContent).toBe(source.fullText);
    expect([...container.querySelectorAll("mark")].some((mark) => mark.textContent.includes("unmodelled"))).toBe(false);
    expect(scrollIntoView).toHaveBeenCalledWith({ behavior: "smooth", block: "center" });
  });

  it("shows coverage when the source tab is opened without selecting a claim", async () => {
    await render();
    await click([...container.querySelectorAll('[role="tab"]')].find((tab) => tab.textContent === i18n.t("data.abox.source")));
    expect(container.querySelectorAll("mark").length).toBeGreaterThan(0);
    expect(container.querySelector('mark[data-selected="true"]')).toBeNull();
  });

  it("uses document-wide offsets for nested segments, keeps astral characters and splits overlapping quotes", async () => {
    const ranges = evidenceRanges(reference, statements);
    expect(ranges[1]).toEqual({ start: 7, end: 10, statement: 2 });
    await act(async () => { await Promise.resolve(); root.render(createElement(EvidenceText, { text: source.fullText, ranges, selected: 2 })); });
    expect(container.textContent).toBe(source.fullText);
    expect(container.querySelector("span")?.textContent).toBe("Intro \u{1F600}");
    expect(container.querySelector('mark[data-selected="true"]')?.textContent).toBe("Ada");
    expect(groupIndividuals(statements, "en")).toHaveLength(2);
  });
});
