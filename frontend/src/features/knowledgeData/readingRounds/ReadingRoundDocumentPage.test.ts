// @vitest-environment happy-dom
import { act, createElement, type ComponentProps, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readSourceDocument, type SourceDocument } from "../../../api/content/sourcesApi";
import type { ReadingRound, ReadingUnit } from "../../../api/knowledgeData/readingRoundsApi";
import { getRegest } from "../../../api/knowledgeData/regestApi";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import {
  LABEL,
  servedRegest,
  text,
  TYPE,
  type FixtureStatement,
  type Said,
} from "../../../vendor/regest-view/testing/servedRegest";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import { RoundDocument } from "./ReadingRoundDocumentPage";
import { placeOf, unitProgress } from "./unitProgress";

const { readRole } = vi.hoisted(() => ({ readRole: vi.fn() }));
vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));
vi.mock("../../../api/knowledgeData/regestApi", () => ({ getRegest: vi.fn() }));
vi.mock("../../../api/knowledgeData/readingRoundsApi", async (original) => ({
  ...(await original()),
  putVerdict: vi.fn((_round: string, _item: number, verdict: object) =>
    Promise.resolve({ annotator: "reader-1", ...verdict }),
  ),
}));
vi.mock("../../../api/content/itemsApi", () => ({ getRoleItem: readRole }));
vi.mock("../../../api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: () => Promise.resolve({ terms: [] }),
}));
vi.mock("../../../session/sessionContext", () => ({
  useSession: () => ({ session: { status: "signedIn", session: { account: { userId: "reader-1" } } } }),
}));
vi.mock("../../annotation", async (original) => ({ ...(await original()), useLabelListNames: () => null }));
vi.mock("./useReaderComments", () => ({ useReaderComments: () => ({ layer: undefined }) }));
vi.mock("./MissingEntries", () => ({ default: () => null }));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: ReactNode }) =>
    createElement("a", { href: route }, children),
  useWorkspace: () => ({ open: vi.fn(), back: vi.fn() }),
}));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: null }) }));
vi.mock("../../chatReferences", async (original) => ({
  ...(await original()),
  SelectionToChat: ({ children }: { children: ReactNode }) => children,
  AskInChatButton: () => null,
}));

// Fictional terms, people and text; no real person, source or term.
const MODEL = "https://example.invalid/fictional#";
const ENTITY = "https://example.invalid/entities/";
const said = (subject: string, predicate: string, object: Said[2]): Said => [
  `${ENTITY}${subject}`,
  `${predicate.startsWith("http") ? "" : MODEL}${predicate}`,
  object,
];
const words = (start: number, end: number, quote: string) => [{ start, end, quote, source: "urn:source:paragraph.1" }];
const FULL = "Ada petitions; Ada witnesses.";
const statements: FixtureStatement[] = [
  // P1-a: a claim whose petition another statement describes: its card shape finds no nested content, so no card.
  {
    number: 1,
    says: [said("f1", TYPE, `${MODEL}Factoid`), said("f1", "asserts", `${ENTITY}e1`)],
    words: words(4, 13, "petitions"),
  },
  {
    number: 2,
    says: [said("e1", TYPE, `${MODEL}Petition`), said("e1", "petitioner", `${ENTITY}ada`)],
    words: words(4, 13, "petitions"),
  },
  // P1-b: two statements introduce Ada; her card holds one entity control.
  {
    number: 3,
    says: [said("ada", TYPE, `${MODEL}Person`), said("ada", LABEL, text("Ada"))],
    words: words(0, 3, "Ada"),
  },
  { number: 4, says: [said("ada", TYPE, `${MODEL}Person`)], words: words(15, 18, "Ada") },
  // P1-b: two attestations of the same words; the view shows one mention.
  {
    number: 5,
    says: [said("a5", TYPE, `${MODEL}Attestation`), said("a5", "attests", `${ENTITY}ada`)],
    words: words(0, 3, "Ada"),
  },
  {
    number: 6,
    says: [said("a6", TYPE, `${MODEL}Attestation`), said("a6", "attests", `${ENTITY}ada`)],
    words: words(0, 3, "Ada"),
  },
];
const VIEW = {
  schema: "dmw-abox-view/1",
  content: {
    evidence: { classes: [`${MODEL}Attestation`] },
    entity_links: [`${MODEL}attests`],
    entities: [{ classes: [`${MODEL}Person`] }],
    statements: { content: [`${MODEL}asserts`] },
  },
};
const bound = () =>
  Promise.resolve({
    reference: "view@v1",
    itemId: "view",
    kind: "artifact",
    name: "Fictional view",
    text: "",
    textIsTurtle: false,
    definition: VIEW,
    markdown: null,
  });
const unbound = () =>
  Promise.reject(
    new UiErrorException({
      kind: "problem",
      problem: {
        type: "urn:dmw:error:resource_not_found",
        title: "",
        status: 404,
        detail: "",
        instance: "",
        code: "resource_not_found",
        requestId: "",
        details: { resource_kind: "role", role: "abox_view" },
      },
    }),
  );
const PARTS = [
  { key: "urn:source:whole", text: FULL, start: null, end: null, parents: [] },
  {
    key: "urn:source:paragraph.1",
    text: FULL,
    start: 0,
    end: 29,
    parents: ["urn:source:whole"],
    kind: "paragraph",
    ordinal: 1,
  },
];
const source: SourceDocument = {
  ref: { documentId: "fictional", version: "version" },
  corpusId: "fictional-corpus",
  key: "Fictional entry",
  metadata: {},
  fullText: FULL,
  unitContexts: new Map(),
  tree: { segmentType: "entry", path: "", start: 0, end: 0, context: null, children: [] },
  segments: [{ segmentPath: "paragraph.1", segmentType: "paragraph", text: FULL, start: 0, end: 29 }],
};
const roundOf = (project: string): ReadingRound => ({
  roundId: "round-1",
  projectId: project,
  title: "Fictional round",
  leads: ["lead-1"],
  annotators: ["reader-1"],
  documents: [
    {
      number: 1,
      document: "fictional@version",
      sources: ["result-1#7"],
      assembled: false,
      readers: ["reader-1"],
      part: "fictional@version",
      progress: { erased: false, units: {}, judged: new Map() },
    },
  ],
  errorTypes: "errors@v1",
  commentRequiredFor: [],
  slotTypes: "slots@v1",
  open: true,
  blind: false,
  sees: "all",
  mayDelete: false,
  holdsRight: false,
});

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
  vi.mocked(readSourceDocument).mockResolvedValue(source);
  vi.mocked(getRegest).mockResolvedValue(
    servedRegest([{ source: "result-1#7", model: `model@${"a".repeat(40)}`, statements }], {
      document: { id: "fictional", version: "version" },
      parts: PARTS,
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
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

/** The round document as its reader opens it, with the units D counts and the mentions its entity statements hold. */
async function open(
  project: string,
  units: ReadonlyMap<number, ReadingUnit>,
  parts = new Map<number, ReadonlyMap<string, readonly string[]>>(),
  more: Partial<ComponentProps<typeof RoundDocument>> = {},
) {
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(
          SourceDocumentContext.Provider,
          { value: READ_THROUGH },
          createElement(RoundDocument, {
            round: roundOf(project),
            item: 1,
            verdicts: [],
            readings: [],
            readerNumbers: new Map(),
            applying: new Map(),
            parts,
            units,
            sent: [],
            reruns: [],
            instructions: [],
            reload: vi.fn(),
            ...more,
          }),
        ),
      ),
    );
    await Promise.resolve();
  });
  for (let round = 0; round < 4; round += 1)
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20));
    });
}

/** The controls on the page, each a unit the reader can give a verdict on, on a card (a closed fold is one click away) or in the list. */
const controls = () =>
  [...container.querySelectorAll<HTMLElement>("[data-reading-unit]")].filter(
    (unit) => unit.querySelector("button") !== null,
  );
const reachable = () => new Set(controls().map((unit) => unit.dataset["readingUnit"]));
const listed = () =>
  [...container.querySelectorAll("section")].find(
    (section) => section.querySelector("h2, h3, h4")?.textContent === i18n.t("data.readingRounds.notOnCard"),
  );

describe("a reader can always give a verdict on every unit the round counts (C-B29)", () => {
  it("offers a control for every unit D counts, where the view draws it on no card", async () => {
    // Spec: the orchestrator, 19 Dec: "the set of units D counts equals the set of units with a control on the page (cards
    // plus the list), and done is reachable": a claim drawn as no card (P1-a), two entity statements of one individual and
    // two mentions of the same words (P1-b). Each control saves the reader's verdict, so judging them all reaches done.
    readRole.mockImplementation(bound);
    const units = new Map<number, ReadingUnit>([
      [1, "claim"],
      [3, "entity"],
      [4, "entity"],
      [5, "mention"],
      [6, "mention"],
    ]);
    // Ada's statement 3 holds a mention of its own, judged on its own (a held mention).
    const held = new Map([[3, new Map([[`${ENTITY}a6`, []]])]]);
    await open("project-bound", units, held);
    const counted = new Set([...[...units.keys()].map((number) => placeOf(number, null)), placeOf(3, `${ENTITY}a6`)]);
    expect(reachable()).toEqual(counted);
    // One control per unit, never a card's and the list's at once.
    expect(controls()).toHaveLength(counted.size);
    // A unit in the list reads by its kind and its words, in view, not only to a screen reader.
    expect(
      [...(listed()?.querySelectorAll("li > [role=group] > p") ?? [])].map((label) => label.textContent),
    ).toContain(i18n.t("data.readingRounds.claimOf", { words: "petitions" }));
    // Judging every control the page offers judges every unit D counts: done is reached, and no control is lost on the way.
    for (const unit of controls())
      await act(async () => {
        unit.querySelector("button")?.click();
        await new Promise((resolve) => setTimeout(resolve, 20));
      });
    for (let round = 0; round < 3; round += 1)
      await act(async () => {
        await new Promise((resolve) => setTimeout(resolve, 20));
      });
    expect(reachable()).toEqual(counted);
    // One control per unit, never a card's and the list's at once.
    expect(controls()).toHaveLength(counted.size);
    expect(container.textContent).toContain(
      unitProgress(i18n.t, { entity: 2, mention: 3, claim: 1 }, { entity: 2, mention: 3, claim: 1 }),
    );
  });

  it("does so for a result whose release binds no view, read with the project's current one", async () => {
    // Spec: document-view.md, the recorded departure from DV-4: the web reads such a result with the project's current
    // view, while D counts every statement of it as a claim (DV-5); C (one owner of the view a result reads with) is open.
    readRole.mockImplementation((_project: string, _role: string, commit: string | null) =>
      commit === null ? bound() : unbound(),
    );
    const units = new Map<number, ReadingUnit>(statements.map((statement) => [statement.number, "claim"]));
    await open("project-unbound-release", units);
    expect(reachable()).toEqual(new Set([...units.keys()].map((number) => placeOf(number, null))));
  });
});

describe("a reader who reads some of the round's documents", () => {
  // Spec: knowledge-data.md, "Who reads and manages what" (PRV-185): documents and readers go by the round's numbers.
  it("opens a document by its number, steps to their next one and reads the others under their numbers", async () => {
    readRole.mockImplementation(bound);
    const closed = { ...roundOf("project-numbers"), open: false };
    const [read] = closed.documents;
    if (read === undefined) throw new Error("one document");
    const round = {
      ...closed,
      documents: [
        { ...read, number: 1, document: "other@version", sources: ["result-9#7"] },
        { ...read, number: 3 },
        { ...read, number: 5 },
      ],
    };
    const said = { number: 1, verdict: "accept" as const, errorType: null, comment: "", part: null };
    await open("project-numbers", new Map([[1, "claim"]]), undefined, {
      round,
      item: 3,
      verdicts: ["reader-1", "reader-4", "gone"].map((annotator) => ({ ...said, annotator })),
      readerNumbers: new Map([
        ["reader-1", 1],
        ["reader-4", 4],
      ]),
    });
    for (const name of ["Reader 1: ", "Reader 4: ", "A former reader: "]) expect(container.textContent).toContain(name);
    expect(container.textContent).toContain("Document 2 of 3");
    const asked = JSON.stringify(vi.mocked(getRegest).mock.lastCall);
    expect(asked).toContain("result-1#7");
    expect(asked).not.toContain("result-9#7");
    const next = [...container.querySelectorAll("a")].find((link) => link.textContent.startsWith("Next"));
    expect(next?.getAttribute("href")).toBe(appPaths.readingRoundDocument("round-1", 5));
  });
});
