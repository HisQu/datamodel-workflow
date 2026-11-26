// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { InstanceStatement } from "../../../../api/knowledgeData/knowledgeDataDecoders";
import i18n from "../../../../i18n";
import TextWithStatements from "./TextWithStatements";

// How the reader names its marks and follows an address; the rest of the reader is TextWithStatements.test.ts.
const { readRole } = vi.hoisted(() => ({ readRole: vi.fn() }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project-kinds" }) }));
vi.mock("../../../../api/content/itemsApi", () => ({ getRoleItem: readRole }));
vi.mock("../../../../api/content/ontologyApi", async (original) => ({ ...await original(), listOntologyTerms: () => Promise.resolve({ terms: [] }) }));
vi.mock("../../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children), useWorkspace: () => ({ open: vi.fn() }) }));
vi.mock("../../../chatReferences", async (original) => ({ ...await original(), SelectionToChat: ({ children }: { children: ReactNode }) => children, AskInChatButton: () => null }));

// A fictional single-line font for the measured lanes.
beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(Range.prototype, "getClientRects").mockImplementation(function (this: Range) {
    const width = (this.endOffset - this.startOffset) * 10;
    return (width > 0 ? [{ left: this.startOffset * 10, right: this.endOffset * 10, top: 0, bottom: 16, width, height: 16 }] : []) as unknown as DOMRectList;
  });
  vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

// Fictional terms and text; no real person, source or term.
const MODEL = "https://example.invalid/fictional#";
const ENTITY = "https://example.invalid/entities/";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const triple = (subject: string, predicate: string, object: string) => `<${ENTITY}${subject}> <${predicate}> ${object} .`;
const statement = (number: number, triples: string[]): InstanceStatement => ({ number, iri: "", triples, note: "", evidence: [] });
const source = { ref: { documentId: "document", version: "version" }, fullText: "Ada petitions.", segments: [{ segmentPath: "paragraph.1", segmentType: "paragraph", start: 0, end: 14, text: "Ada petitions." }], metadata: {} };
it("numbers a kind only where it repeats, the mark and its card alike, and opens the card an address names", async () => {
  // Spec: document-view.md §1 ("a local number where needed to tell several records of the same kind apart"; "Keep a
  // shareable target … Reopen its representation and target after reload") and the package 2 contract ("never a bare
  // '#4'"). Two petitions read "#1 Petition" and "#2 Petition" on their marks and cards; the address names the second.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] }, statements: { content: [`${MODEL}asserts`] } } } }));
  const petition = (number: number, start: number, end: number) => ({
    ...statement(number, [triple(`f${String(number)}`, TYPE, `<${MODEL}Factoid>`), triple(`f${String(number)}`, `${MODEL}asserts`, `<${ENTITY}p${String(number)}>`), triple(`p${String(number)}`, TYPE, `<${MODEL}Petition>`)]),
    evidence: [{ segment: "document@version#paragraph.1", segmentIri: "", start, end, quote: "" }],
  });
  const onTarget = vi.fn();
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: source, project: "project-kinds", results: [{ source: "result-k", model: `model@${"k".repeat(40)}`, accepted: true, statements: [petition(1, 0, 3), petition(2, 4, 13)] }],
        annotations: null, askInProject: undefined, askWith: null, target: "result-k#2", onTarget,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const bars = [...container.querySelectorAll("button[data-annotation-id][aria-pressed]")].map((bar) => bar.getAttribute("aria-label"));
    expect(bars).toEqual(["#1 Petition: Ada", "#2 Petition: petitions"]);
    const second = container.querySelector<HTMLElement>('li[data-statements~="result-k#2"]');
    expect(second?.textContent).toContain("#2");
    expect(second?.classList.contains("app-evidence-focused")).toBe(true);
    // Choosing the other card writes it to the address.
    await act(async () => { container.querySelector<HTMLElement>('li[data-statements~="result-k#1"]')?.click(); await Promise.resolve(); });
    expect(onTarget).toHaveBeenLastCalledWith("result-k#1");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});
