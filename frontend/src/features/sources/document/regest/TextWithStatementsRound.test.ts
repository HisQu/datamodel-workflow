// @vitest-environment happy-dom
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

// A reading round's order on the regest view (`entitiesFirst`); how the view reads on a Run is TextWithStatements*.test.ts.
const { readRole } = vi.hoisted(() => ({ readRole: vi.fn() }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project-round" }) }));
vi.mock("../../../../api/content/itemsApi", () => ({ getRoleItem: readRole }));
vi.mock("../../../../api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: () => Promise.resolve({ terms: [] }),
}));
vi.mock("../../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
  useWorkspace: () => ({ open: vi.fn(), back: vi.fn() }),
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

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  Element.prototype.scrollIntoView = vi.fn();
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
const open = async (entitiesFirst: boolean) => {
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(TextWithStatements, {
          document: source,
          project: "project-round",
          regest: servedRegest([
            { source: "result-r", model: `model@${"r".repeat(40)}`, statements: [claim, attested] },
          ]),
          accepted: true,
          annotations: null,
          askInProject: undefined,
          askWith: null,
          entitiesFirst,
        }),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
};
/** Whether `first` stands before `second` in the page. */
const before = (first: Element | null, second: Element | null) =>
  first !== null && second !== null && (first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
const textPart = () => container.querySelector('section[id="segment-paragraph.1"]');
const entities = () => container.querySelector("#regest-entities");
const claimCard = () => container.querySelector('li[data-statements~="result-r#1"]');

it("reads a reading round's document as the source text, then its entities, then its statements", async () => {
  // Spec: the owner, 16 Dec 18:19: "make sure the text is at the top (as before) just as we said the entities and the
  // assertions were switched"; 15 Dec 12:29: "show the entity cards first … Then the cards for the claims".
  await open(true);
  expect(before(textPart(), entities())).toBe(true);
  expect(before(entities(), claimCard())).toBe(true);
  // The text stands alone: the statements are no longer drawn inside its parts.
  expect(textPart()?.contains(claimCard())).toBe(false);
  // With no cards under it, a text is no pinned scroll area that would cut off and fade over the comment box opened in
  // it (Daniel's notes of 16 Dec: "the viewer's bounding box runs over the input elements").
  expect(container.querySelector(".app-pinned-text")).toBeNull();
});

it("keeps a Run's order: each part's statements under its text, the entities after them", async () => {
  // Spec: IM-DOCUMENTS, 25 Nov 02:23: "Cards below the text, as Daniel has them"; Daniel's order, entities after the texts.
  await open(false);
  expect(textPart()?.contains(claimCard())).toBe(true);
  expect(before(claimCard(), entities())).toBe(true);
  // Pinned (#261), a part's text stays in view while its cards scroll under it.
  expect(textPart()?.querySelector(".app-pinned-text")).not.toBeNull();
});
