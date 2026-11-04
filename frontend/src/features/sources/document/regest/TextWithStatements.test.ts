// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { InstanceStatement } from "../../../../api/knowledgeData/knowledgeDataDecoders";
import i18n from "../../../../i18n";
import TextWithStatements from "./TextWithStatements";

// The project menu's choice, which a Run's page keeps while the menu moves on (useOpenedProject).
const { chosen, readRole } = vi.hoisted(() => ({ chosen: { project: "project-a" }, readRole: vi.fn() }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: chosen.project }) }));
vi.mock("../../../../api/content/itemsApi", () => ({ getRoleItem: readRole }));
vi.mock("../../../../api/content/ontologyApi", async (original) => ({ ...await original(), listOntologyTerms: () => Promise.resolve({ terms: [] }) }));
vi.mock("../../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children), useWorkspace: () => ({ open: vi.fn() }) }));
vi.mock("../../../chatReferences", () => ({ SelectionToChat: ({ children }: { children: ReactNode }) => children, AskInChatButton: () => null }));

// A fictional person and their attestation; no real person, source or term.
const MODEL = "https://example.invalid/fictional#";
const ENTITY = "https://example.invalid/entities/";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const LABEL = "http://www.w3.org/2000/01/rdf-schema#label";
const triple = (subject: string, predicate: string, object: string) => `<${ENTITY}${subject}> <${predicate}> ${object} .`;
const statement = (number: number, triples: string[]): InstanceStatement => ({
  number, iri: "", triples, note: "", evidence: [{ segment: "document@version#paragraph.1", segmentIri: "", start: 0, end: 3, quote: "Ada" }],
});
const named = statement(1, [triple("ada", TYPE, `<${MODEL}Person>`), triple("ada", LABEL, '"Ada Fictional"')]);
const attested = statement(2, [triple("att", TYPE, `<${MODEL}Attestation>`), triple("att", `${MODEL}attests`, `<${ENTITY}ada>`)]);
const source = { ref: { documentId: "document", version: "version" }, fullText: "Ada petitions.", segments: [{ segmentPath: "paragraph.1", segmentType: "paragraph", start: 0, end: 14, text: "Ada petitions." }], metadata: {} };
const outsideFolds = (container: HTMLElement) => {
  const copy = container.cloneNode(true) as HTMLElement;
  copy.querySelectorAll("details").forEach((fold) => { fold.remove(); });
  return copy.textContent;
};

it("lays out a project's statements by its own profile, whichever project the menu chooses later", async () => {
  // Spec: Sol review 1, R3 (4 Nov): AB-5 gives each project its own profile, and a Run's page stays on its project
  // when the menu moves on. Project A folds attestations; project B folds persons. A's person stays open.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation((projectId: string) => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}${projectId === "project-a" ? "Attestation" : "Person"}`] } } } }));
  const container = document.createElement("div");
  const root = createRoot(container);
  const show = async () => {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: source, project: "project-a", results: [{ source: "result-a", model: `model@${"a".repeat(40)}`, accepted: true, statements: [named, attested] }],
        annotations: null, askInProject: "project-a", askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
  };
  try {
    chosen.project = "project-b";
    await show();
    expect(outsideFolds(container)).toContain("Ada Fictional");
    expect(readRole).not.toHaveBeenCalledWith("project-b", expect.anything());
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});
