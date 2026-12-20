// @vitest-environment happy-dom
import { act, createElement, useEffect, useState, type ReactNode } from "react";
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

// The page's jumps and its "Zurück" (#266, #267); how marks and cards read is TextWithStatementsMarks.test.ts.
const { readRole, history } = vi.hoisted(() => ({
  readRole: vi.fn(),
  history: { steps: new Array<string | null>(), back: (): void => undefined },
}));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project-jumps" }) }));
vi.mock("../../../../api/content/itemsApi", () => ({ getRoleItem: readRole }));
vi.mock("../../../../api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: () => Promise.resolve({ terms: [] }),
}));
// The workspace's Back: the browser's one step back, here through the address below.
vi.mock("../../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
  useWorkspace: () => ({
    open: vi.fn(),
    back: () => {
      history.back();
    },
  }),
}));
vi.mock("../../../chatReferences", async (original) => ({
  ...(await original()),
  SelectionToChat: ({ children }: { children: ReactNode }) => children,
  AskInChatButton: () => null,
}));

// Fictional terms and text; no real person, source or term.
const MODEL = "https://example.invalid/fictional#";
const ENTITY = "https://example.invalid/entities/";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const triple = (subject: string, predicate: string, object: Said[2]): Said => [
  `${ENTITY}${subject}`,
  predicate,
  object,
];
const source = {
  ref: { documentId: "document", version: "version" },
  fullText: "Ada petitions.",
  segments: [{ segmentPath: "paragraph.1", segmentType: "paragraph", start: 0, end: 14, text: "Ada petitions." }],
  metadata: {},
};
// A petition Ada takes part in, and Ada attested on her words: a person with a card of her own.
const claim: FixtureStatement = {
  number: 1,
  note: "",
  words: [{ start: 4, end: 14, quote: "petitions." }],
  says: [
    triple("f1", TYPE, `${MODEL}Factoid`),
    triple("f1", `${MODEL}asserts`, `${ENTITY}e1`),
    triple("e1", TYPE, `${MODEL}Petition`),
    triple("e1", `${MODEL}petitioner`, `${ENTITY}ada`),
    triple("ada", TYPE, `${MODEL}Person`),
  ],
};
const attested: FixtureStatement = {
  number: 2,
  note: "",
  words: [{ start: 0, end: 3, quote: "Ada" }],
  says: [
    triple("a2", TYPE, `${MODEL}Attestation`),
    triple("a2", `${MODEL}attests`, `${ENTITY}ada`),
    triple("ada", TYPE, `${MODEL}Person`),
    triple("ada", LABEL, text("Ada")),
  ],
};
const ADA = `entity:${ENTITY}ada`;

/** The page's address as a history of the keys it named: a jump adds a step, anything else changes the last in place. */
function Address({ opening }: { readonly opening: string | null }) {
  const [steps, setSteps] = useState<readonly (string | null)[]>([opening]);
  useEffect(() => {
    history.steps = [...steps];
    history.back = () => {
      setSteps((all) => all.slice(0, -1));
    };
  });
  return createElement(TextWithStatements, {
    document: source,
    project: "project-jumps",
    regest: servedRegest([{ source: "result-j", model: `model@${"j".repeat(40)}`, statements: [claim, attested] }]),
    accepted: true,
    annotations: null,
    askInProject: undefined,
    askWith: null,
    target: steps.at(-1) ?? null,
    onTarget: (key: string | null, jump: boolean) => {
      setSteps((all) => (jump ? [...all, key] : [...all.slice(0, -1), key]));
    },
  });
}

let container: HTMLDivElement;
let root: Root;
let scrolled: ReturnType<typeof vi.fn<(options?: boolean | ScrollIntoViewOptions) => void>>;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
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
  scrolled = vi.fn<(options?: boolean | ScrollIntoViewOptions) => void>();
  Element.prototype.scrollIntoView = scrolled;
  readRole.mockImplementation(() =>
    Promise.resolve({
      definition: {
        schema: "dmw-abox-view/1",
        content: {
          evidence: { classes: [`${MODEL}Attestation`] },
          entity_links: [`${MODEL}attests`],
          entities: [{ classes: [`${MODEL}Person`] }],
          statements: { content: [`${MODEL}asserts`] },
        },
      },
    }),
  );
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
const open = async (opening: string | null = null) => {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(Address, { opening })));
    await Promise.resolve();
  });
  await settle();
};
// A jump lands a frame later.
const settle = async () => {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
};
const click = async (element: HTMLElement | null | undefined) => {
  await act(async () => {
    element?.focus();
    element?.click();
    await Promise.resolve();
  });
  await settle();
};
const entityBars = () => [...container.querySelectorAll<HTMLElement>("button[data-annotation-id^='evidence:entity:']")];
const layerBox = () => container.querySelector<HTMLInputElement>("input[type=checkbox]");
const back = () =>
  [...container.querySelectorAll<HTMLButtonElement>("button")].find(
    (button) => button.textContent === i18n.t("shell.back"),
  );
const card = (key: string) => container.querySelector<HTMLElement>(`li[data-statements~=${JSON.stringify(key)}]`);
const entityCard = () => container.querySelector<HTMLElement>(`li[data-entity=${JSON.stringify(`${ENTITY}ada`)}]`);
const adaLink = () =>
  [...(card("result-j#1")?.querySelectorAll<HTMLButtonElement>("button.app-link") ?? [])].find((button) =>
    button.textContent.includes("Ada"),
  );

it("leads from a linked entity in a card to its words and their mark, and back to the earlier key, leaving the entity layer as the reader set it", async () => {
  // Spec: #267 (a linked entity in a statement card leads to its text place and its annotation, and reads as a link);
  // Q3: A (each jump a step in the tab's history, so its Back and "Zurück" return); the orchestrator, 7 Dec: a jump
  // that shows a layer the reader turned off doesn't change that choice, and Back restores the earlier key.
  await open();
  await click(card("result-j#1"));
  expect(history.steps).toEqual([null, "result-j#1"]);
  await click(adaLink());
  expect(history.steps).toEqual([null, "result-j#1", ADA]);
  expect(entityBars().map((bar) => bar.getAttribute("aria-label"))).toEqual(["Person: Ada"]);
  expect(document.activeElement).toBe(entityBars()[0]);
  expect(layerBox()?.checked).toBe(false);
  await click(back());
  expect(history.steps).toEqual([null, "result-j#1"]);
  expect(entityBars()).toEqual([]);
  expect(layerBox()?.checked).toBe(false);
  expect(card("result-j#1")?.classList.contains("app-evidence-focused")).toBe(true);
});

it("leads from an entity's mark to its card, also from the mark a link revealed, and only the reader's jumps are steps", async () => {
  // Spec: #266 (a click on a mark's bar leads to the entity's card); Sol review of 7 Dec (a mark a link revealed leads
  // to its card too); the orchestrator, 7 Dec: only a jump the reader makes is a step: not a layer toggle or a hover;
  // the card a jump lands on shows as chosen, also while the pointer rests on another card.
  await open();
  await click(adaLink());
  await click(entityBars()[0]);
  expect(document.activeElement).toBe(entityCard());
  expect(entityBars()).toHaveLength(1);
  expect(history.steps).toEqual([null, ADA]);
  const hover = async (element: HTMLElement | null | undefined) => {
    await act(async () => {
      element?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
      await Promise.resolve();
    });
  };
  await hover(card("result-j#1"));
  expect(card("result-j#1")?.classList.contains("app-evidence-focused")).toBe(true);
  expect(entityCard()?.classList.contains("app-evidence-focused")).toBe(true);
  await click(layerBox());
  await hover(entityBars()[0]);
  expect(history.steps).toEqual([null, ADA]);
});

it("opens at the page's top, choosing nothing and saying nothing, for a key no longer on the page", async () => {
  // Spec: the orchestrator, 7 Dec: Back to a key whose statement or entity isn't on the page (another result loaded)
  // lands at the page top with no error.
  await open("result-gone#4");
  expect(container.querySelector(".app-evidence-focused")).toBeNull();
  expect(scrolled.mock.contexts).toContain(container.firstElementChild);
  expect(back()).toBeUndefined();
});
