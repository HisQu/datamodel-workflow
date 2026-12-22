// @vitest-environment happy-dom
import fs from "node:fs";
import path from "node:path";
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  LABEL,
  servedRegest,
  text,
  type FixtureStatement,
  type Said,
} from "../../../../vendor/regest-view/testing/servedRegest";
import i18n from "../../../../i18n";
import TextWithStatements from "./TextWithStatements";

// The reader's one reading state (M4 P4a): the pinned text, the entity boxes by part, the folds by level, and a clause's
// bracket. The rest of the reader is TextWithStatements.test.ts and TextWithStatementsMarks.test.ts.
const { readRole } = vi.hoisted(() => ({ readRole: vi.fn() }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: null }) }));
vi.mock("../../../../api/content/itemsApi", () => ({ getRoleItem: readRole }));
vi.mock("../../../../api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: () => Promise.resolve({ terms: [] }),
}));
vi.mock("../../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
  useWorkspace: () => ({ open: vi.fn() }),
}));
vi.mock("../../../chatReferences", async (original) => ({
  ...(await original()),
  SelectionToChat: ({ children }: { children: ReactNode }) => children,
  AskInChatButton: () => null,
}));

// A fictional single-line font for the measured lanes.
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  Element.prototype.scrollIntoView = vi.fn();
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(Range.prototype, "getClientRects").mockImplementation(function (this: Range) {
    const width = (this.endOffset - this.startOffset) * 10;
    return (width > 0
      ? [{ left: this.startOffset * 10, right: this.endOffset * 10, top: 0, bottom: 16, width, height: 16 }]
      : []) as unknown as DOMRectList;
  });
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  window.localStorage.clear();
});

// Fictional terms and text of two parts; no real person, source or term.
const MODEL = "https://example.invalid/fictional#";
const ENTITY = "https://example.invalid/entities/";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const triple = (subject: string, predicate: string, object: Said[2]): Said => [
  `${ENTITY}${subject}`,
  predicate,
  object,
];
const at = (start: number, end: number) => [{ start, end, quote: "" }];
const statement = (number: number, says: Said[], words: FixtureStatement["words"]): FixtureStatement => ({
  number,
  says,
  note: "",
  words,
});
const source = {
  ref: { documentId: "document", version: "version" },
  fullText: "Ada petitions. Bea answers.",
  metadata: {},
  segments: [
    { segmentPath: "paragraph.1", segmentType: "paragraph", start: 0, end: 15, text: "Ada petitions. " },
    { segmentPath: "paragraph.2", segmentType: "paragraph", start: 15, end: 27, text: "Bea answers." },
  ],
};
const profile = (content: Record<string, unknown>) => {
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content } }));
};
const petition = (number: number, start: number, end: number) =>
  statement(
    number,
    [
      triple(`f${String(number)}`, TYPE, `${MODEL}Factoid`),
      triple(`f${String(number)}`, `${MODEL}asserts`, `${ENTITY}e${String(number)}`),
      triple(`e${String(number)}`, TYPE, `${MODEL}Petition`),
    ],
    at(start, end),
  );

// Each test reads its own project, whose view the page keeps once read.
async function shown(root: Root, project: string, statements: FixtureStatement[]) {
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(TextWithStatements, {
          document: source,
          project,
          regest: servedRegest([{ source: "result-r", model: `model@${project.slice(-1).repeat(40)}`, statements }]),
          accepted: true,
          annotations: null,
          askInProject: undefined,
          askWith: null,
        }),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}
const click = async (element: Element | null | undefined) => {
  await act(async () => {
    (element as HTMLElement | null)?.click();
    await Promise.resolve();
  });
};
const button = (container: HTMLElement, name: string) =>
  [...container.querySelectorAll("button")].find((each) => each.textContent === name);

const CONTROLS = ".app-regest-controls";

// Spec: #261 keeps the text in view while its cards are read; what a person types into is never under it. A part's
// text passes the Run's message box on its way up the pane in a window of any height, so the order decides. The
// levels others give what meets the bands: a mark (AnnotationTextEditor, `z-10`), a review's decision bar
// (DecisionBar, `z-20`, before the text it holds as evidence) and the open phone sidebar (Sidebar, `z-30`).
it("orders the pinned text, its controls and a Run's message box between the marks and the open sidebar", async () => {
  const [MARK, DECISION_BAR, OPEN_SIDEBAR] = [10, 20, 30];
  profile({ statements: { content: [`${MODEL}asserts`] } });
  const style = document.createElement("style");
  const css = "../../../../theme/base/pinned-reading.css";
  style.textContent = fs.readFileSync(path.resolve(import.meta.dirname, css), "utf8");
  const [container, box] = [document.createElement("div"), document.createElement("div")];
  box.className = "app-run-message-box";
  document.head.append(style);
  document.body.append(container, box);
  const root = createRoot(container);
  const levelOf = (band: Element | null) => (band === null ? NaN : Number(getComputedStyle(band).zIndex));
  try {
    await shown(root, "project-o", [petition(1, 0, 3)]);
    const text = levelOf(container.querySelector(".app-pinned-text"));
    const controls = levelOf(container.querySelector(CONTROLS));
    expect(text).toBeGreaterThan(MARK);
    expect(text).toBeGreaterThanOrEqual(DECISION_BAR);
    expect(controls).toBeGreaterThan(text);
    expect(levelOf(box)).toBeGreaterThan(controls);
    expect(levelOf(box)).toBeLessThan(OPEN_SIDEBAR);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    for (const each of [style, container, box]) each.remove();
  }
});

it("pins the text by default, unpins and pins it again, and remembers the reader's choice", async () => {
  // Spec: IM-THREAD 2 Dec 14:15, "pinned by default and unpinnable so that you can always have the current context within
  // reach"; Q1 A (3 Dec): the text of the part whose cards you read stays at the top with the controls; 3 Dec 10:00, "You
  // can also pin it back after unpinning"; unpinning is remembered like the level, per person in the browser.
  await i18n.changeLanguage("en");
  profile({ evidence: { classes: [`${MODEL}Attestation`] }, statements: { content: [`${MODEL}asserts`] } });
  const container = document.createElement("div");
  let root = createRoot(container);
  const pinnedParts = () => container.querySelectorAll(".app-pinned-text").length;
  try {
    await shown(root, "project-p", [petition(1, 0, 3), petition(2, 15, 18)]);
    expect(container.querySelector(CONTROLS)).not.toBeNull();
    expect(pinnedParts()).toBe(2);
    await click(button(container, "Unpin text"));
    expect(container.querySelector(CONTROLS)).toBeNull();
    expect(pinnedParts()).toBe(0);
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    root = createRoot(container);
    await shown(root, "project-p", [petition(1, 0, 3), petition(2, 15, 18)]);
    expect(pinnedParts()).toBe(0);
    await click(button(container, "Pin text"));
    expect(pinnedParts()).toBe(2);
    expect(button(container, "Unpin text")).toBeDefined();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});

it("marks entities part by part, and the row's box ticks all parts, shows a mixed state and clears them", async () => {
  // Spec: IM-THREAD 2 Dec 14:18, the "Entitätsannotation" checkbox "per subentry", plus one that ticks head and all
  // subentries at once (#265). Daniel's viewer starts with none marked.
  await i18n.changeLanguage("en");
  profile({
    evidence: { classes: [`${MODEL}Attestation`] },
    mentions: [`${MODEL}Mention`],
    entity_links: [`${MODEL}attests`],
    entities: [{ classes: [`${MODEL}Person`] }],
    statements: {
      content: [`${MODEL}asserts`],
      participation: { property: `${MODEL}participation`, actor: `${MODEL}actor`, role: `${MODEL}role` },
    },
  });
  // A petition by each person, who is attested on their own words (an entity has words only where a statement names it).
  const by = (number: number, who: string, start: number, end: number) =>
    statement(
      number,
      [
        triple(`f${String(number)}`, TYPE, `${MODEL}Factoid`),
        triple(`f${String(number)}`, `${MODEL}asserts`, `${ENTITY}e${String(number)}`),
        triple(`e${String(number)}`, TYPE, `${MODEL}Petition`),
        triple(`e${String(number)}`, `${MODEL}participation`, `${ENTITY}p${String(number)}`),
        triple(`p${String(number)}`, `${MODEL}actor`, `${ENTITY}${who}`),
        triple(who, TYPE, `${MODEL}Person`),
      ],
      at(start, end),
    );
  const attested = (number: number, who: string, start: number, end: number) =>
    statement(
      number,
      [
        triple(`a${String(number)}`, TYPE, `${MODEL}Attestation`),
        triple(`a${String(number)}`, `${MODEL}attests`, `${ENTITY}${who}`),
        triple(who, TYPE, `${MODEL}Person`),
      ],
      at(start, end),
    );
  const container = document.createElement("div");
  const root = createRoot(container);
  const entityBars = () =>
    [...container.querySelectorAll("button[data-annotation-id^='evidence:entity:']")].map((bar) =>
      bar.getAttribute("aria-label"),
    );
  const master = () => container.querySelector<HTMLInputElement>(`${CONTROLS} input[type=checkbox]`);
  const partBoxes = () => [...container.querySelectorAll<HTMLInputElement>("section input[type=checkbox]")];
  try {
    await shown(root, "project-e", [
      by(1, "ada", 0, 14),
      by(2, "bea", 15, 27),
      attested(3, "ada", 0, 3),
      attested(4, "bea", 15, 18),
    ]);
    expect(entityBars()).toEqual([]);
    expect(partBoxes().map((box) => box.checked)).toEqual([false, false]);
    await click(partBoxes()[1]);
    expect(entityBars()).toEqual(["Person: Bea"]);
    expect(master()?.indeterminate).toBe(true);
    await click(master());
    expect(entityBars()).toEqual(["Person: Ada", "Person: Bea"]);
    expect(master()?.checked).toBe(true);
    expect(partBoxes().map((box) => box.checked)).toEqual([true, true]);
    await click(master());
    expect(entityBars()).toEqual([]);
    expect(master()?.checked).toBe(false);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});

it("names a claim's participant by the person its mention stands for, and lists the claim on that person's card", async () => {
  // Spec: the regest-view-mentions brief (9 Dec): where the data model has a claim name the mention it hangs on, the page
  // shows the person, not the mention record; the view's `mention_path` names the way, over all the page's statements.
  await i18n.changeLanguage("en");
  profile({
    evidence: { classes: [`${MODEL}Attestation`, `${MODEL}Mention`] },
    mentions: [`${MODEL}Mention`],
    entity_links: [`${MODEL}attests`],
    mention_path: [`${MODEL}refersTo`, `${MODEL}attests`],
    entities: [{ classes: [`${MODEL}Person`] }],
    statements: {
      content: [`${MODEL}asserts`],
      participation: { property: `${MODEL}participation`, actor: `${MODEL}actor`, role: `${MODEL}role` },
    },
  });
  const claim = statement(
    1,
    [
      triple("f1", TYPE, `${MODEL}Factoid`),
      triple("f1", `${MODEL}asserts`, `${ENTITY}e1`),
      triple("e1", TYPE, `${MODEL}Petition`),
      triple("e1", `${MODEL}participation`, `${ENTITY}p1`),
      triple("p1", `${MODEL}actor`, `${ENTITY}m1`),
    ],
    at(0, 14),
  );
  const mention = statement(
    2,
    [triple("m1", TYPE, `${MODEL}Mention`), triple("m1", `${MODEL}refersTo`, `${ENTITY}a1`)],
    at(0, 3),
  );
  const person = statement(
    3,
    [
      triple("a1", TYPE, `${MODEL}Attestation`),
      triple("a1", `${MODEL}attests`, `${ENTITY}ada`),
      triple("ada", TYPE, `${MODEL}Person`),
      triple("ada", LABEL, text("Ada Fictional")),
    ],
    at(0, 3),
  );
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await shown(root, "project-m", [claim, mention, person]);
    expect(container.querySelector('li[data-statements~="result-r#1"]')?.textContent).toContain("Ada Fictional");
    expect(container.querySelector(`li[data-entity="${ENTITY}ada"]`)?.textContent).toContain("#1");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});

it("folds a card's evidence closed when 'more' opens it at the essentials, and open at the technical level", async () => {
  // Spec: IM-THREAD 2 Dec 14:16 (#264), under "Wesentliches" such folds "show up collapsed fully"; document-view.md:
  // details show the evidence folded, technical opens it. A card's "more" opens it to the details.
  await i18n.changeLanguage("en");
  profile({ evidence: { classes: [`${MODEL}Attestation`] }, statements: { content: [`${MODEL}asserts`] } });
  const claim = statement(
    1,
    [
      triple("f1", TYPE, `${MODEL}Factoid`),
      triple("f1", `${MODEL}asserts`, `${ENTITY}e1`),
      triple("e1", TYPE, `${MODEL}Petition`),
      triple("f1", `${MODEL}rests`, `${ENTITY}a1`),
      triple("a1", TYPE, `${MODEL}Attestation`),
    ],
    at(0, 3),
  );
  const container = document.createElement("div");
  const root = createRoot(container);
  const evidenceFold = () => container.querySelector<HTMLDetailsElement>("li[data-statements] details");
  try {
    await shown(root, "project-f", [claim]);
    expect(evidenceFold()).toBeNull();
    await click(button(container, "more"));
    expect(evidenceFold()?.open).toBe(false);
    await click(button(container, "Technical"));
    expect(evidenceFold()?.open).toBe(true);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});

it("brackets a clause's passage, naming its statement, and leaves its words clear at rest", async () => {
  // Spec: document-view.md A5, "A non-obstance reading has a bracket linked to its explicit reading and members", and A2,
  // "Resting text is readable. Marks are thin labelled lines"; Johannes, 3 Dec 11:45, "this n.o. clause is not proerly
  // visible". A statement's own words keep the straight line.
  await i18n.changeLanguage("en");
  profile({
    evidence: { classes: [`${MODEL}Attestation`] },
    statements: { content: [`${MODEL}asserts`], clause: `${MODEL}hasClause` },
    conclusions: { premises: `${MODEL}derivedFrom` },
  });
  const owner = statement(
    1,
    [
      triple("f1", TYPE, `${MODEL}Factoid`),
      triple("f1", `${MODEL}asserts`, `${ENTITY}e1`),
      triple("e1", TYPE, `${MODEL}Provision`),
      triple("e1", `${MODEL}hasClause`, `${ENTITY}c1`),
      triple("c1", TYPE, `${MODEL}NonObstance`),
    ],
    at(0, 3),
  );
  const reading = statement(
    2,
    [
      triple("r1", TYPE, `${MODEL}Reading`),
      triple("r1", `${MODEL}hasBody`, `${ENTITY}c1`),
      triple("c1", TYPE, `${MODEL}NonObstance`),
    ],
    at(4, 13),
  );
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await shown(root, "project-c", [owner, reading]);
    const bars = [...container.querySelectorAll("button[data-annotation-id][aria-pressed]")];
    const bracket = bars.find((bar) => bar.getAttribute("aria-label")?.includes("for statement #1") === true);
    expect(bracket?.classList.contains("app-mark-bracket")).toBe(true);
    expect(
      bars
        .find((bar) => bar.getAttribute("aria-label")?.startsWith("#1") === true)
        ?.classList.contains("app-mark-bracket"),
    ).toBe(false);
    expect(container.querySelectorAll(".app-evidence-highlighted")).toHaveLength(0);
    // The bracket leads to its statement, as a statement's line does.
    await click(bracket);
    expect(
      container.querySelector('li[data-statements~="result-r#1"]')?.classList.contains("app-evidence-focused"),
    ).toBe(true);
    // Over a line break the bracket closes only at its words' first and last piece, whatever order the lanes draw them in.
    vi.spyOn(Range.prototype, "getClientRects").mockImplementation(function (this: Range) {
      const at = (start: number, end: number, line: number) => ({
        left: start * 10,
        right: end * 10,
        top: line * 40,
        bottom: line * 40 + 16,
        width: (end - start) * 10,
        height: 16,
      });
      const { startOffset: start, endOffset: end } = this;
      return (end <= start
        ? []
        : end - start > 5
          ? [at(start, start + 5, 0), at(0, end - start - 5, 1)]
          : [at(start, end, 0)]) as unknown as DOMRectList;
    });
    await shown(root, "project-w", [owner, reading]);
    const pieces = [...container.querySelectorAll<HTMLElement>(".app-mark-bracket")].sort(
      (a, b) => parseFloat(a.style.top) - parseFloat(b.style.top),
    );
    expect(
      pieces.map((piece) => [
        piece.classList.contains("app-mark-bracket-from-before"),
        piece.classList.contains("app-mark-bracket-goes-on"),
      ]),
    ).toEqual([
      [false, true],
      [true, false],
    ]);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});
