// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { LABEL, servedRegest, text, type FixtureStatement, type Said } from "../../../../vendor/regest-view/testing/servedRegest";
import i18n from "../../../../i18n";
import TextWithStatements from "./TextWithStatements";

// The page's jumps and its "Zurück" (#266, #267); how marks and cards read is TextWithStatementsMarks.test.ts.
const { readRole } = vi.hoisted(() => ({ readRole: vi.fn() }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project-jumps" }) }));
vi.mock("../../../../api/content/itemsApi", () => ({ getRoleItem: readRole }));
vi.mock("../../../../api/content/ontologyApi", async (original) => ({ ...await original(), listOntologyTerms: () => Promise.resolve({ terms: [] }) }));
vi.mock("../../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children), useWorkspace: () => ({ open: vi.fn() }) }));
vi.mock("../../../chatReferences", async (original) => ({ ...await original(), SelectionToChat: ({ children }: { children: ReactNode }) => children, AskInChatButton: () => null }));

// Fictional terms and text; no real person, source or term.
const MODEL = "https://example.invalid/fictional#";
const ENTITY = "https://example.invalid/entities/";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const triple = (subject: string, predicate: string, object: Said[2]): Said => [`${ENTITY}${subject}`, predicate, object];
const source = { ref: { documentId: "document", version: "version" }, fullText: "Ada petitions.", segments: [{ segmentPath: "paragraph.1", segmentType: "paragraph", start: 0, end: 14, text: "Ada petitions." }], metadata: {} };
// A petition Ada takes part in, and Ada attested on her words: a person with a card of her own.
const claim: FixtureStatement = { number: 1, note: "", words: [{ start: 4, end: 14, quote: "petitions." }], says: [triple("f1", TYPE, `${MODEL}Factoid`),
  triple("f1", `${MODEL}asserts`, `${ENTITY}e1`), triple("e1", TYPE, `${MODEL}Petition`), triple("e1", `${MODEL}petitioner`, `${ENTITY}ada`), triple("ada", TYPE, `${MODEL}Person`)] };
const attested: FixtureStatement = { number: 2, note: "", words: [{ start: 0, end: 3, quote: "Ada" }], says: [triple("a2", TYPE, `${MODEL}Attestation`), triple("a2", `${MODEL}attests`, `${ENTITY}ada`), triple("ada", TYPE, `${MODEL}Person`), triple("ada", LABEL, text("Ada"))] };
const ADA = `${ENTITY}ada`;

let container: HTMLDivElement;
let root: Root;
const onTarget = vi.fn();
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(Range.prototype, "getClientRects").mockImplementation(function (this: Range) {
    const width = (this.endOffset - this.startOffset) * 10;
    return (width > 0 ? [{ left: this.startOffset * 10, right: this.endOffset * 10, top: 0, bottom: 16, width, height: 16 }] : []) as unknown as DOMRectList;
  });
  vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: {
    evidence: { classes: [`${MODEL}Attestation`] }, entity_links: [`${MODEL}attests`], entities: [{ classes: [`${MODEL}Person`] }], statements: { content: [`${MODEL}asserts`] },
  } } }));
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
      document: source, project: "project-jumps", regest: servedRegest([{ source: "result-j", model: `model@${"j".repeat(40)}`, statements: [claim, attested] }]), accepted: true,
      annotations: null, askInProject: undefined, askWith: null, onTarget,
    })));
    await Promise.resolve();
  });
  await settle();
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  onTarget.mockClear();
});
// A jump moves once its step is in the history, and lands a frame later.
const settle = async () => { await act(async () => { await new Promise((resolve) => setTimeout(resolve, 40)); }); };
const click = async (element: HTMLElement | null | undefined) => { await act(async () => { element?.focus(); element?.click(); await Promise.resolve(); }); await settle(); };
const entityBars = () => [...container.querySelectorAll<HTMLElement>("button[data-annotation-id^='evidence:entity:']")];
const layerBox = () => container.querySelector<HTMLInputElement>("input[type=checkbox]");
const back = () => [...container.querySelectorAll<HTMLButtonElement>("button")].find((button) => button.textContent === i18n.t("shell.back"));
const card = (key: string) => container.querySelector<HTMLElement>(`li[data-statements~=${JSON.stringify(key)}]`);

it("leads from a linked entity in a card to its words and their mark, and back, leaving the entity layer as the reader set it", async () => {
  // Spec: #267 (a linked entity in a statement card leads to its text place and its annotation, and reads as a link);
  // the orchestrator, 7 Dec: a jump that opens a layer the reader turned off doesn't change that choice, and
  // "Zurück" restores the earlier key and leaves the layer as the reader set it; #266: "Zurück" for every jump.
  expect(layerBox()?.checked).toBe(false);
  await click(card("result-j#1"));
  expect(onTarget).toHaveBeenLastCalledWith("result-j#1");
  const link = [...card("result-j#1")?.querySelectorAll<HTMLButtonElement>("button.app-link") ?? []].find((button) => button.textContent.includes("Ada"));
  expect(link).toBeDefined();
  await click(link);
  expect(entityBars().map((bar) => bar.getAttribute("aria-label"))).toEqual(["Person: Ada"]);
  expect(document.activeElement).toBe(entityBars()[0]);
  expect(layerBox()?.checked).toBe(false);
  expect(onTarget).toHaveBeenLastCalledWith(`entity:${ADA}`);
  await click(back());
  expect(entityBars()).toEqual([]);
  expect(layerBox()?.checked).toBe(false);
  expect(onTarget).toHaveBeenLastCalledWith("result-j#1");
  expect(card("result-j#1")?.classList.contains("app-evidence-focused")).toBe(true);
  expect(document.activeElement).toBe(link);
});

it("leads from an entity's mark to its card in the entity overview, and back to the mark", async () => {
  // Spec: #266 (a click on a mark's bar leads to the entity's card; "Zurück" returns to where the reader came from).
  await click(layerBox());
  const bar = entityBars()[0];
  await click(bar);
  const entityCard = container.querySelector<HTMLElement>(`li[data-entity=${JSON.stringify(ADA)}]`);
  expect(document.activeElement).toBe(entityCard);
  await click(back());
  expect(document.activeElement).toBe(entityBars()[0]);
  expect(back()).toBeUndefined();
  expect(layerBox()?.checked).toBe(true);
});
