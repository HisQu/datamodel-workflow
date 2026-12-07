// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readSourceDocument, type SourceDocument } from "../../../api/content/sourcesApi";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import i18n from "../../../i18n";
import { ISSUE_STATEMENT_PARAMETER } from "../../../shared/routing/appPaths";
import { READ_THROUGH } from "../../sources/document/sourceDocumentCache";
import { SourceDocumentContext } from "../../sources/document/useSourceDocument";
import ABoxView from "./ABoxView";
import type { UnrecordedInstanceData } from "./aboxViewModel";

vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));
vi.mock("../../../shell/workspace", () => ({ WorkspaceLink: ({ children, route }: { children: ReactNode; route?: string }) => createElement("a", { href: route }, children), useWorkspace: () => ({ open: vi.fn() }) }));
// Without a project the term owner reads no terms: they are named by their local names.
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: null }) }));

// Fictional people; no real person or source.
const reference = "fictional@version";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const LABEL = "http://www.w3.org/2000/01/rdf-schema#label";
const span = (start: number, end: number, quote: string, document = reference) => ({ segment: `${document}#paragraph.1`, segmentIri: "", start, end, quote });
const statements: InstanceStatement[] = [
  { number: 1, iri: "", note: "", triples: [`<urn:dmw:entity:bert> <${TYPE}> <https://example.invalid/Person> .`, `<urn:dmw:entity:bert> <${LABEL}> "Bert" .`], evidence: [span(11, 15, "Bert")] },
  { number: 2, iri: "", note: "", triples: [`<urn:dmw:entity:ada> <${TYPE}> <https://example.invalid/Person> .`, `<urn:dmw:entity:ada> <https://example.invalid/knows> <urn:dmw:entity:bert> .`], evidence: [span(7, 10, "Ada")] },
  { number: 3, iri: "", note: "", triples: [`<urn:dmw:entity:ada> <${TYPE}> <https://example.invalid/Scholar> .`], evidence: [span(7, 15, "Ada Bert")] },
];
const source: SourceDocument = {
  ref: { documentId: "fictional", version: "version" }, corpusId: "fictional-corpus", key: "Fictional people", metadata: {},
  fullText: "Intro \u{1F600}Ada Bert unmodelled.",
  unitContexts: new Map(), segments: [{ segmentPath: "paragraph.1", segmentType: "paragraph", text: "\u{1F600}Ada Bert unmodelled.", start: 6, end: 26 }],
};
const proposal = (overrides: Partial<UnrecordedInstanceData> = {}): UnrecordedInstanceData => ({
  source: "fictional-thread#7", projectId: undefined, project: null, document: reference, model: `model@${"c".repeat(40)}`, accepted: false, instanceStatements: statements, ...overrides,
});
let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(readSourceDocument).mockResolvedValue(source);
  Element.prototype.scrollIntoView = vi.fn();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  vi.clearAllMocks();
});
const render = async (extraction: UnrecordedInstanceData) => {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(SourceDocumentContext.Provider, { value: READ_THROUGH }, createElement(ABoxView, { extraction }))));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
};
const lines = () => [...container.querySelectorAll("li[data-statements]")];

describe("instance data in its one view", () => {
  it("draws the statements beside the part of the text that says them, counted as claims, with the Turtle one click away", async () => {
    // Spec: F154 (decided 10:54): the review shows the statements in the regest component the Documents page
    // uses, with the Turtle one click away; F84 H-21: claims are counted, not triples.
    await render(proposal());
    expect(readSourceDocument).toHaveBeenCalledWith({ documentId: "fictional", version: "version" }, expect.any(AbortSignal));
    expect(container.textContent).toContain("3 statements · 2 individuals");
    const part = container.querySelector('section[aria-label="Paragraph 1"]');
    // The text itself, without the labels of the bars drawn under it (Johannes, 4 Nov 10:46: statements' spans as bars).
    expect([...(part?.querySelectorAll("[data-annotation-source]") ?? [])].map((piece) => piece.textContent).join("")).toContain("\u{1F600}Ada Bert unmodelled.");
    // Bert, named only, shows by the value Ada's statement gives (O-1): two lines, each once.
    expect(lines()).toHaveLength(2);
    expect(lines().every((line) => part?.contains(line) === true)).toBe(true);
    const turtle = [...container.querySelectorAll("details")].find((element) => element.querySelector("summary")?.textContent === i18n.t("data.abox.technical"));
    expect(turtle?.open).toBe(false);
    expect(turtle?.querySelector("pre")?.textContent).toBe([...new Set(statements.flatMap((statement) => statement.triples))].join("\n"));
  });

  it("draws a proposal's statements apart from accepted ones", async () => {
    // Spec: F154: the regest shows proposed statements, told apart from accepted ones.
    await render(proposal());
    expect(lines().map((line) => line.textContent.includes(i18n.t("sources.document.regest.proposed")))).toEqual([true, true]);
    await render(proposal({ accepted: true }));
    expect(lines().some((line) => line.textContent.includes(i18n.t("sources.document.regest.proposed")))).toBe(false);
  });

  it("offers to report a data model gap only from statements D recorded, cited by D's key", async () => {
    // Spec: J-XD1 A (an issue's occurrence is DMW's statement reference), round 4: capture cites only what D recorded,
    // `<result>/statements/<n>`; output not recorded offers none, even where its entry is known.
    const recorded = "01a24e00-0000-7000-8000-00000000a0a1#7";
    await render(proposal({ source: recorded, projectId: "fictional-project", recordedAs: recorded }));
    const capture = [...container.querySelectorAll("a")].filter((link) => link.textContent === i18n.t("data.abox.addIssue"));
    const cited = capture.map((link) => new URL(link.getAttribute("href") ?? "", "http://dmw.test").searchParams.get(ISSUE_STATEMENT_PARAMETER));
    expect(cited).toContain(`${recorded}/statements/2`);
    await render(proposal({ source: recorded, projectId: "fictional-project", recordedAs: null }));
    expect(container.textContent).not.toContain(i18n.t("data.abox.addIssue"));
  });

  it("still shows a statement with no words in the text drawn", async () => {
    // Spec: F154 with W-15: a review shows everything it would accept; evidence may lie in another document.
    const elsewhere: InstanceStatement = { number: 4, iri: "", note: "", triples: [`<urn:dmw:entity:cleo> <${TYPE}> <https://example.invalid/Person> .`, `<urn:dmw:entity:cleo> <${LABEL}> "Cleo" .`], evidence: [span(0, 4, "Cleo", "another@version")] };
    await render(proposal({ instanceStatements: [...statements, elsewhere] }));
    const heading = [...container.querySelectorAll("h4")].find((element) => element.textContent === i18n.t("sources.document.regest.unplaced"));
    expect(heading?.parentElement?.textContent).toContain("Cleo");
    expect(container.querySelector('section[aria-label="Paragraph 1"]')?.textContent).not.toContain("Cleo");
  });
});
