// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { InstanceStatement } from "../../../../api/knowledgeData/knowledgeDataDecoders";
import { listDisplaySegments } from "../../../../api/content/documentSegments";
import i18n from "../../../../i18n";
import TextWithStatements from "./TextWithStatements";

// The project the page is in, its tab's (Q-37).
const { chosen, readRole, termsShown } = vi.hoisted(() => ({ chosen: { project: "project-a" }, readRole: vi.fn(), termsShown: { list: [] as unknown[] } }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: chosen.project }) }));
vi.mock("../../../../api/content/itemsApi", () => ({ getRoleItem: readRole }));
vi.mock("../../../../api/content/ontologyApi", async (original) => ({ ...await original(), listOntologyTerms: () => Promise.resolve({ terms: termsShown.list }) }));
vi.mock("../../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children), useWorkspace: () => ({ open: vi.fn() }) }));
vi.mock("../../../chatReferences", async (original) => ({ ...await original(), SelectionToChat: ({ children }: { children: ReactNode }) => children, AskInChatButton: () => null }));

// Spec: P3/S3 exercises the measured renderer with a fictional single-line font.
beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(Range.prototype, "getClientRects").mockImplementation(function (this: Range) {
    const width = (this.endOffset - this.startOffset) * 10;
    return (width > 0 ? [{ left: this.startOffset * 10, right: this.endOffset * 10, top: 0, bottom: 16, width, height: 16 }] : []) as unknown as DOMRectList;
  });
  vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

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
// BND06: a paragraph owns text on both sides of a contained child.
const splitSource = { ...source, segments: listDisplaySegments(source.fullText, { context: null, path: "", segmentType: "document", start: 0, end: 14, children: [
  { context: null, path: "paragraph.1", segmentType: "paragraph", start: 0, end: 14, children: [{ context: null, path: "paragraph.1/word.1", segmentType: "word", start: 4, end: 13, children: [] }] },
] }) };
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

it("numbers only the statements a card reads, not a line that only names someone", async () => {
  // Spec: usability round 3 (4 Nov), P2: "Number only statements. Show entities inside them"; Daniel's viewer numbers
  // statements about events and states (render_vita). Where the profile shapes a card, a line that names no event or
  // state by its content properties carries no number, in its card or in the text, at Details where the fold shows.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); window.localStorage.setItem("dmw.regest.detailLevel", "details");
  await i18n.changeLanguage("en"); Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] }, statements: { content: [`${MODEL}asserts`] } } } }));
  const claim = statement(1, [triple("f1", TYPE, `<${MODEL}Factoid>`), triple("f1", `${MODEL}asserts`, `<${ENTITY}petition>`), triple("petition", TYPE, `<${MODEL}Petition>`)]);
  const person = { ...named, number: 2 };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    chosen.project = "project-c";
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: source, project: "project-c", results: [{ source: "result-c", model: `model@${"c".repeat(40)}`, accepted: true, statements: [claim, person] }],
        annotations: null, askInProject: "project-c", askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const lines = [...container.querySelectorAll("li[data-statements]")].map((line) => line.textContent);
    // Its number and kind (25 Nov, as Daniel's page); below the text, its card leads with its words (Johannes, 25 Nov 02:23).
    expect(lines.find((line) => line.includes("Petition"))).toContain("#1");
    expect(container.querySelector("li[data-statements] blockquote")?.textContent).toBe("Ada");
    expect(lines.find((line) => line.includes("Ada Fictional"))).not.toContain("#");
    // Usability round 5 (4 Nov), P3: "'4 more' … reads as part of that card, and it doesn't say more of what · Set it
    // apart from the cards and name what it holds": the fold says what it holds and is no card's part.
    const fold = container.querySelector("li > details > summary");
    expect(fold?.textContent).toBe("1 more line: evidence and names");
    expect(fold?.closest("li[data-statements]")).toBeNull();
    // Its words are drawn as the annotations' labelled bar, read as its card (Johannes, 4 Nov 10:46: "I don'T see the
    // spans"): one interactive bar on the text, for the statement only, named in full by its kind, however cramped.
    const bars = [...container.querySelectorAll("button[data-annotation-id][aria-pressed]")];
    expect(bars.map((bar) => bar.getAttribute("aria-label"))).toEqual(["#1 Petition: Ada"]);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); }); window.localStorage.removeItem("dmw.regest.detailLevel");
  }
});

it("draws no bar on the words of a name-only record that a numbered line shows as a value", async () => {
  // Spec: #202 step 2 and IM-DOCUMENTS ("Daniel's numbered line bars"): only a real statement gets a number and a
  // bar. A record that only names the petitioner, absorbed into the petition's line, stays plain evidence.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] }, statements: { content: [`${MODEL}asserts`] } } } }));
  const claim = { ...statement(1, [triple("f1", TYPE, `<${MODEL}Factoid>`), triple("f1", `${MODEL}asserts`, `<${ENTITY}petition>`), triple("petition", TYPE, `<${MODEL}Petition>`), triple("petition", `${MODEL}by`, `<${ENTITY}ada>`)]),
    evidence: [{ segment: "document@version#paragraph.1", segmentIri: "", start: 4, end: 13, quote: "petitions" }] };
  const person = { ...named, number: 2 };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    chosen.project = "project-d";
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: source, project: "project-d", results: [{ source: "result-d", model: `model@${"d".repeat(40)}`, accepted: true, statements: [claim, person] }],
        annotations: null, askInProject: "project-d", askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    // The person's line is absorbed into the petition's: one line, one number.
    expect(container.querySelector("li[data-statements]")?.getAttribute("data-statements")).toBe("result-d#1 result-d#2");
    const tags = [...container.querySelectorAll("button[data-annotation-id][aria-pressed] > span:last-child")];
    expect(tags.map((tag) => tag.textContent)).toEqual(["#1 Petition"]);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("reveals the evidence-only line when its words are selected", async () => {
  // Spec: O-1 / EvidenceFocus: either side leads to the other; the part's evidence fold must not conceal the selected
  // line (Sol re-check R7, 4 Nov; the reviewer's witness, kept as written).
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] } } } }));
  const evidence = statement(1, [triple("att", TYPE, `<${MODEL}Attestation>`)]);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: source, project: "probe-fold", results: [{ source: "fold-result", model: `model@${"d".repeat(40)}`, accepted: true, statements: [evidence] }],
        annotations: null, askInProject: undefined, askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const words = container.querySelector<HTMLElement>("[data-evidence-at]");
    expect(words).not.toBeNull();
    await act(async () => { words?.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })); await Promise.resolve(); });
    const selectedLine = container.querySelector("li[data-statements].app-evidence-focused");
    expect(selectedLine).not.toBeNull();
    expect(selectedLine?.closest("details")?.hasAttribute("open") ?? true).toBe(true);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it.each([false, true])("shows entity cards with original source names (split parent: %s, BND06 S2)", async (split) => {
  // Spec: Daniel's viewer, the bar (4 Nov): after a vita's texts, its conclusions and the cards of persons, places
  // and benefices (render_vita), built by the entities coder's RegestSections from the project's profile (AB-5).
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] }, entities: [{ classes: [`${MODEL}Person`], title: [{ language: "en", text: "Persons" }] }] } } }));
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: split ? splitSource : source, project: "project-e", results: [{ source: "result-e", model: `model@${"e".repeat(40)}`, accepted: true, statements: [named, attested] }],
        annotations: null, askInProject: undefined, askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const section = container.querySelector("#regest-entities");
    expect(section).not.toBeNull();
    expect(section?.textContent).toContain("Ada Fictional");
    expect(section?.querySelector("dd button .app-link")?.textContent.trim()).toBe("Paragraph 1");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it.each([false, true])("heads each source once with its date and archive (split parent: %s, BND06 S1)", async (split) => {
  // Spec: Daniel's viewer, the bar (4 Nov): render_vita's header ("N source texts · dated Y1–Y2 · M statements", with
  // the review status) and render_source's meta (the text's date and archive reference); orchestrator 11:02: "those
  // are what a historian sees first". Which classes and properties give them is the project's profile (AB-5).
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: {
    evidence: { classes: [`${MODEL}Attestation`] },
    texts: { classes: [`${MODEL}Regest`], date: [`${MODEL}dateRecord`], archive: [`${MODEL}inArchive`] },
    dates: { classes: [`${MODEL}DateRecord`], year: `${MODEL}year`, month: `${MODEL}month`, day: `${MODEL}day` },
  } } }));
  const regest = statement(1, [
    triple("regest1", TYPE, `<${MODEL}Regest>`), triple("regest1", `${MODEL}dateRecord`, `<${ENTITY}date1>`), triple("regest1", `${MODEL}inArchive`, `<${ENTITY}archive1>`),
    triple("date1", TYPE, `<${MODEL}DateRecord>`), triple("date1", `${MODEL}year`, '"1455"'), triple("date1", `${MODEL}month`, '"--08"'), triple("date1", `${MODEL}day`, '"---26"'),
    triple("archive1", TYPE, `<${MODEL}Unit>`), triple("archive1", LABEL, '"S 484 184vs."'),
  ]);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: split ? splitSource : source, project: "project-h", results: [{ source: "result-h", model: `model@${"f".repeat(40)}`, accepted: true, statements: [regest] }],
        annotations: null, askInProject: undefined, askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    expect(container.querySelector("p")?.textContent).toBe(`${split ? "2 source texts" : "1 source text"} · sources dated 1455 · 1 statement`); // Daniel's facts line (25 Nov)
    const head = container.querySelector('section[aria-label="Paragraph 1"] p');
    expect(head?.textContent).toContain("26 Aug 1455");
    expect(head?.textContent).toContain("S 484 184vs.");
    expect([...container.querySelectorAll('section[aria-label="Paragraph 1"] > div:first-child > p')].filter((part) => part.textContent.includes("S 484 184vs."))).toHaveLength(1);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("names a text's archive reference once, in its head, not again as an entity card", async () => {
  // Spec: usability round 5 (4 Nov), P3: "Archive references show three times: in the header, in the text and as an
  // 'Other' card · keep each archive reference once". As in the extraction, a statement of its own introduces it; as a
  // profile may, this one classes the text as evidence, so its archive row stands in the evidence layer (Sol loop r1, S1).
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: {
    evidence: { classes: [`${MODEL}Attestation`, `${MODEL}Regest`] },
    texts: { classes: [`${MODEL}Regest`], archive: [`${MODEL}inArchive`] },
    entities: [{ classes: [`${MODEL}Person`], title: [{ language: "en", text: "Persons" }] }],
  } } }));
  const regest = statement(1, [triple("regest1", TYPE, `<${MODEL}Regest>`), triple("regest1", `${MODEL}inArchive`, `<${ENTITY}archive1>`)]);
  const archive = statement(2, [triple("archive1", TYPE, `<${MODEL}Unit>`), triple("archive1", LABEL, '"S 9 99vs."')]);
  const person = { ...named, number: 3 };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: source, project: "project-archive", results: [{ source: "result-archive", model: `model@${"c".repeat(40)}`, accepted: true, statements: [regest, archive, person] }],
        annotations: null, askInProject: undefined, askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    expect(container.querySelector('section[aria-label="Paragraph 1"] p')?.textContent).toContain("S 9 99vs.");
    const cards = container.querySelector("#regest-entities");
    expect(cards?.textContent).toContain("Ada Fictional");
    expect(cards?.textContent).not.toContain("S 9 99vs.");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("colours a statement's bars by its kind's class, the same in every language, and keeps them on every part with its words", async () => {
  // Spec: usability round 4 (4 Nov), P2: "Colour does not follow the kind … the colour seems to follow the label text ·
  // Give each class one fixed colour in every language". P3 replaces owning-part suppression: identity and colour
  // follow a statement through all parts that contain its anchors.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  Element.prototype.scrollIntoView = vi.fn();
  termsShown.list = [{ iri: `${MODEL}Petition`, kind: "class", labels: [{ text: "Supplik", language: "de" }, { text: "Petition", language: "en" }], definition: null, parents: [], domain: [], range: [], module: "m@c" }];
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] }, statements: { content: [`${MODEL}asserts`] } } } }));
  const twoParts = { ...source, fullText: ["Ada petitions.", "Ada again."].join(String.fromCharCode(10)), segments: [{ segmentPath: "paragraph.1", segmentType: "paragraph", start: 0, end: 14, text: "Ada petitions." }, { segmentPath: "paragraph.2", segmentType: "paragraph", start: 15, end: 25, text: "Ada again." }] };
  const claim: InstanceStatement = {
    number: 1, iri: "", note: "",
    triples: [triple("f1", TYPE, `<${MODEL}Factoid>`), triple("f1", `${MODEL}asserts`, `<${ENTITY}petition>`), triple("petition", TYPE, `<${MODEL}Petition>`)],
    evidence: [{ segment: "document@version#paragraph.1", segmentIri: "", start: 0, end: 3, quote: "Ada" }, { segment: "document@version#paragraph.2", segmentIri: "", start: 15, end: 18, quote: "Ada" }, { segment: "document@version#paragraph.2", segmentIri: "", start: 19, end: 25, quote: "again." }],
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  const show = async (language: string) => {
    await i18n.changeLanguage(language);
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: twoParts, project: "project-t", results: [{ source: "result-t", model: `model@${"d".repeat(40)}`, accepted: true, statements: [claim] }],
        annotations: null, askInProject: undefined, askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const tags = (path: string) => [...container.querySelectorAll(`section[aria-label="${path}"] button[data-annotation-id][aria-pressed]`)] as HTMLElement[];
    return { first: tags("Paragraph 1"), second: tags("Paragraph 2") };
  };
  try {
    const english = await show("en");
    expect(english.first).toHaveLength(1);
    expect(english.second).toHaveLength(2);
    // Read now: the German render updates these same elements (Sol review 5, P3: the comparison was with itself).
    const englishColour = english.second[0]?.style.getPropertyValue("--mark-color");
    expect(englishColour).toBeTruthy();
    const german = await show("de");
    expect(german.second).toHaveLength(2);
    expect(german.second[0]?.style.getPropertyValue("--mark-color")).toBe(englishColour);
  } finally {
    termsShown.list = [];
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("gives two kinds on one text colours far apart, not two near-identical greens", async () => {
  // Spec: usability round 5 (4 Nov), P3: "#3 papal provision and #6 Dispensation are near-identical greens · Give each
  // kind a distinct colour". Hashed from their classes, these two fictional kinds' hues lie 6° apart.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] }, statements: { content: [`${MODEL}asserts`] } } } }));
  const claimOf = (number: number, kind: string, start: number, end: number): InstanceStatement => ({
    number, iri: "", note: "",
    triples: [triple(`f${String(number)}`, TYPE, `<${MODEL}Factoid>`), triple(`f${String(number)}`, `${MODEL}asserts`, `<${ENTITY}e${String(number)}>`), triple(`e${String(number)}`, TYPE, `<${MODEL}${kind}>`)],
    evidence: [{ segment: "document@version#paragraph.1", segmentIri: "", start, end, quote: "" }],
  });
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: source, project: "project-hues", results: [{ source: "result-hues", model: `model@${"b".repeat(40)}`, accepted: true, statements: [claimOf(1, "Transfer", 0, 3), claimOf(2, "Vacancy", 4, 13)] }],
        annotations: null, askInProject: undefined, askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const hues = [...container.querySelectorAll<HTMLElement>("button[data-annotation-id][aria-pressed]")].map((mark) => Number(/hsl\((\d+)/.exec(mark.style.getPropertyValue("--mark-color"))?.[1]));
    expect(hues).toHaveLength(2);
    const [first = 0, second = 0] = hues;
    const apart = Math.min(Math.abs(first - second), 360 - Math.abs(first - second));
    expect(apart).toBeGreaterThanOrEqual(30);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("draws a statement's bars where its words are shown, when its evidence names an enclosing segment", async () => {
  // Spec: Sol review R12 (4 Nov): the server anchors a quote on an enclosing segment (`#entry.1`) while the text shows
  // its leaf parts; the numbered statement still carries its labelled bars on its words (Johannes, 06:51: "the
  // annotation view is a must with the spans").
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] } } } }));
  const nested = { ...source, fullText: "Ada petitions.", segments: [{ segmentPath: "entry.1/paragraph.1", segmentType: "paragraph", start: 0, end: 14, text: "Ada petitions." }] };
  const claim: InstanceStatement = {
    number: 1, iri: "", note: "",
    triples: [triple("petition", TYPE, `<${MODEL}Petition>`), triple("petition", `${MODEL}by`, '"Ada"')],
    evidence: [{ segment: "document@version#entry.1", segmentIri: "", start: 0, end: 3, quote: "Ada" }],
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: nested, project: "project-r12", results: [{ source: "result-r12", model: `model@${"a".repeat(40)}`, accepted: true, statements: [claim] }],
        annotations: null, askInProject: undefined, askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    expect(container.querySelector("li[data-statements]")?.textContent).toContain("Petition");
    expect([...container.querySelectorAll("button[data-annotation-id][aria-pressed]")].map((bar) => bar.getAttribute("aria-label")?.split(":")[0])).toEqual(["#1 Petition"]);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("names a statement another one points to by its number and kind, and chooses its line", async () => {
  // Spec: usability round 5 (4 Nov), P2: an "acknowledges" row showed clipped source fragments and didn't name the
  // statement it points to: "Name the target as '#4 Vacancy' and link it to that card".
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] }, statements: { content: [`${MODEL}asserts`] } } } }));
  const provision = statement(1, [
    triple("f1", TYPE, `<${MODEL}Factoid>`), triple("f1", `${MODEL}asserts`, `<${ENTITY}provision>`),
    triple("provision", TYPE, `<${MODEL}Provision>`), triple("provision", `${MODEL}acknowledges`, `<${ENTITY}vacancy>`),
  ]);
  const vacancy = statement(2, [triple("f2", TYPE, `<${MODEL}Factoid>`), triple("f2", `${MODEL}asserts`, `<${ENTITY}vacancy>`), triple("vacancy", TYPE, `<${MODEL}Vacancy>`)]);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: source, project: "project-refs", results: [{ source: "result-refs", model: `model@${"e".repeat(40)}`, accepted: true, statements: [provision, vacancy] }],
        annotations: null, askInProject: undefined, askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const lines = [...container.querySelectorAll<HTMLElement>("li[data-statements]")];
    const pointing = lines.find((line) => line.textContent.includes("Provision"));
    const pointedAt = lines.find((line) => line.textContent.includes("Vacancy") && !line.textContent.includes("Provision"));
    const reference = [...(pointing?.querySelectorAll("button") ?? [])].find((button) => /^#\d+ Vacancy$/.test(button.textContent));
    expect(reference).toBeDefined();
    expect(pointedAt?.classList.contains("app-evidence-focused")).toBe(false);
    await act(async () => { reference?.click(); await Promise.resolve(); });
    expect(pointedAt?.classList.contains("app-evidence-focused")).toBe(true);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("names a statement a conclusion points to by its number and kind too, and chooses its line", async () => {
  // Spec: Sol review round 7 (4 Nov), P2: a conclusion's card reads as any statement's (ConclusionsSection), so its
  // value naming another shown statement reads "#1 Vacancy" and chooses that line, as beside the text.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  Element.prototype.scrollIntoView = vi.fn();
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] }, statements: { content: [`${MODEL}asserts`] }, conclusions: { premises: `${MODEL}derivedFrom` } } } }));
  const vacancy = statement(1, [triple("f1", TYPE, `<${MODEL}Factoid>`), triple("f1", `${MODEL}asserts`, `<${ENTITY}vacancy>`), triple("vacancy", TYPE, `<${MODEL}Vacancy>`)]);
  const concluded = statement(2, [
    triple("f2", TYPE, `<${MODEL}Factoid>`), triple("f2", `${MODEL}asserts`, `<${ENTITY}provision>`), triple("f2", `${MODEL}derivedFrom`, `<${ENTITY}f1>`),
    triple("provision", TYPE, `<${MODEL}Provision>`), triple("provision", `${MODEL}acknowledges`, `<${ENTITY}vacancy>`),
  ]);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: source, project: "project-concluded", results: [{ source: "result-concluded", model: `model@${"f".repeat(40)}`, accepted: true, statements: [vacancy, concluded] }],
        annotations: null, askInProject: undefined, askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const section = container.querySelector("#regest-conclusions");
    expect(section?.textContent).toContain("Provision");
    // In the card's row, not the "Based on" chip, which names the same premise.
    const acknowledges = [...(section?.querySelectorAll("dt") ?? [])].find((term) => term.textContent === "acknowledges")?.nextElementSibling;
    const reference = [...(acknowledges?.querySelectorAll("button") ?? [])].find((button) => button.textContent === "#1 Vacancy");
    expect(reference).toBeDefined();
    const pointedAt = [...container.querySelectorAll<HTMLElement>("li[data-statements]")].find((line) => line.textContent.includes("Vacancy") && !line.textContent.includes("Provision"));
    await act(async () => { reference?.click(); await Promise.resolve(); });
    expect(pointedAt?.classList.contains("app-evidence-focused")).toBe(true);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

/** The line of release `x`'s statement on a page whose other result comes from release `y`, its binding the view `yView`. */
async function lineOfX(project: string, yView: string): Promise<{ readonly line: HTMLElement | undefined; readonly warned: boolean }> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const [x, y] = ["1".repeat(40), "2".repeat(40)];
  readRole.mockImplementation((_project: string, _role: string, commit: string | null) => (commit === y && yView === "unreachable" ? Promise.reject(new Error("Fictional outage.")) : Promise.resolve({ reference: commit === y ? yView : "view@v1",
    definition: { schema: "dmw-abox-view/1", content: { evidence: { classes: [`${MODEL}Attestation`] }, statements: { content: [`${MODEL}asserts`] } } } })));
  const provision = statement(1, [triple("f1", TYPE, `<${MODEL}Factoid>`), triple("f1", `${MODEL}asserts`, `<${ENTITY}provision>`), triple("provision", TYPE, `<${MODEL}Provision>`),
    triple("provision", `${MODEL}acknowledges`, `<${ENTITY}vacancy>`), triple("provision", `${MODEL}by`, `<${ENTITY}ada>`)]);
  const vacancy = statement(1, [triple("f2", TYPE, `<${MODEL}Factoid>`), triple("f2", `${MODEL}asserts`, `<${ENTITY}vacancy>`), triple("vacancy", TYPE, `<${MODEL}Vacancy>`)]);
  const container = document.createElement("div");
  const root = createRoot(container);
  act(() => {
    root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, { document: source, project, annotations: null, askInProject: undefined, askWith: null, results: [
      { source: "result-x", model: `model@${x}`, accepted: true, statements: [provision] },
      { source: "result-y", model: `model@${y}`, accepted: true, statements: [vacancy, { ...named, number: 2 }] },
    ] })));
  });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); await Promise.resolve(); });
  const shown = { line: [...container.querySelectorAll<HTMLElement>("li[data-statements]")].find((each) => each.dataset["statements"]?.includes("result-x#1")), warned: container.querySelector(".app-notice-warning") !== null };
  await act(async () => { root.unmount(); await Promise.resolve(); });
  return shown;
}

it.each([
  ["pools names, types, name-only lines and links across the releases of one effective view, as before views had releases", "view@v1", true],
  ["shares nothing between results whose views differ", "view@v2", false],
  ["reads a release whose view can't be looked up with the current one, in its group, without a warning", "unreachable", true],
])("%s", async (_behaviour, yView, pooled) => {
  // Spec: document-view.md, "one effective view, one group": one view's results pool as on base a3f228565 (a name, type
  // and link from another release); a differing view shares nothing; an unreadable release's view reads as the current.
  const { line, warned } = await lineOfX(`project-${yView}`, yView);
  expect(warned).toBe(false);
  expect(line?.textContent.includes("Ada Fictional Person")).toBe(pooled);
  expect(line?.dataset["statements"]?.includes("result-y#2")).toBe(pooled);
  expect([...(line?.querySelectorAll("button") ?? [])].some((button) => button.textContent.endsWith("Vacancy"))).toBe(pooled);
});
