// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readSourceDocument, type SourceDocument } from "../../../api/content/sourcesApi";
import { getRegest } from "../../../api/knowledgeData/regestApi";
import i18n from "../../../i18n";
import { ISSUE_STATEMENT_PARAMETER } from "../../../shared/routing/appPaths";
import {
  LABEL,
  servedRegest,
  text,
  TYPE,
  type FixtureStatement,
} from "../../../vendor/regest-view/testing/servedRegest";
import { READ_THROUGH } from "../../sources/document/sourceDocumentCache";
import { SourceDocumentContext } from "../../sources/document/useSourceDocument";
import ABoxView from "./ABoxView";
import type { ABoxSubject } from "./aboxViewModel";

vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));
vi.mock("../../../api/knowledgeData/regestApi", () => ({ getRegest: vi.fn() }));
vi.mock("../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  getRoleItem: vi.fn().mockRejectedValue(new Error("no role bound")),
}));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ children, route }: { children: ReactNode; route?: string }) =>
    createElement("a", { href: route }, children),
  useWorkspace: () => ({ open: vi.fn() }),
}));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: null }) }));

// Fictional people; no real person or source.
const reference = "fictional@version";
const ENTITY = "urn:dmw:entity:";
const PERSON = "https://example.invalid/Person";
const words = (start: number, end: number, quote: string) => [{ start, end, quote, source: "urn:source:paragraph.1" }];
const statements: FixtureStatement[] = [
  {
    number: 1,
    says: [
      [`${ENTITY}bert`, TYPE, PERSON],
      [`${ENTITY}bert`, LABEL, text("Bert")],
    ],
    words: words(11, 15, "Bert"),
  },
  {
    number: 2,
    says: [
      [`${ENTITY}ada`, TYPE, PERSON],
      [`${ENTITY}ada`, "https://example.invalid/knows", `${ENTITY}bert`],
    ],
    words: words(7, 10, "Ada"),
  },
  { number: 3, says: [[`${ENTITY}ada`, TYPE, "https://example.invalid/Scholar"]], words: words(7, 15, "Ada Bert") },
];
// The served text: the whole, then its paragraph by code points of the whole.
const PARTS = [
  { key: "urn:source:whole", text: "Intro \u{1F600}Ada Bert unmodelled.", start: null, end: null, parents: [] },
  {
    key: "urn:source:paragraph.1",
    text: "\u{1F600}Ada Bert unmodelled.",
    start: 6,
    end: 27,
    parents: ["urn:source:whole"],
    kind: "paragraph",
    ordinal: 1,
  },
];
const served = (shown: readonly FixtureStatement[]) =>
  servedRegest([{ source: "fictional-thread#7", statements: shown }], {
    document: { id: "fictional", version: "version" },
    parts: PARTS,
  });
const source: SourceDocument = {
  ref: { documentId: "fictional", version: "version" },
  corpusId: "fictional-corpus",
  key: "Fictional people",
  metadata: {},
  fullText: "Intro \u{1F600}Ada Bert unmodelled.",
  unitContexts: new Map(),
  tree: { segmentType: "entry", path: "", start: 0, end: 0, context: null, children: [] },
  segments: [
    { segmentPath: "paragraph.1", segmentType: "paragraph", text: "\u{1F600}Ada Bert unmodelled.", start: 6, end: 26 },
  ],
};
const proposal = (overrides: Partial<ABoxSubject> = {}): ABoxSubject => ({
  project: "fictional-project",
  document: reference,
  sources: ["fictional-thread#7"],
  accepted: false,
  askInProject: undefined,
  ...overrides,
});
let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(readSourceDocument).mockResolvedValue(source);
  vi.mocked(getRegest).mockResolvedValue(served(statements));
  Element.prototype.scrollIntoView = vi.fn();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.clearAllMocks();
});
const render = async (subject: ABoxSubject, statementParts?: (number: number) => ReactNode) => {
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(
          SourceDocumentContext.Provider,
          { value: READ_THROUGH },
          createElement(ABoxView, { subject, ...(statementParts ? { statementParts } : {}) }),
        ),
      ),
    );
    await Promise.resolve();
  });
  for (let round = 0; round < 3; round += 1)
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
};
const lines = () => [...container.querySelectorAll("li[data-statements]")];

describe("instance data in its one view", () => {
  it("draws a reading round's result as the viewer does, each card's control by the statement's recorded number", async () => {
    // Spec: the owner, 15 Dec: "in the actual viewer we have the claims first / AND ONLY the claims not the entities
    // again as claims". A statement that only names someone is no card of its own; the card that shows it keeps it.
    vi.mocked(getRegest).mockResolvedValue(
      served(statements.slice(0, 2).map((statement, index) => ({ ...statement, number: index + 2 }))),
    );
    await render(proposal(), (number) => createElement("button", { "data-judge": number }, "Judge"));
    expect(lines().map((card) => card.querySelector("[data-judge]")?.getAttribute("data-judge"))).toEqual(["3"]);
  });

  it("draws a statement's parts for every statement, also one a card shows by a value, on that card under its name", async () => {
    // Spec: C-B29 (UI/UX analysis, 19 Dec): a reading round counts every statement D serves as a unit, so its reader
    // judges each one; Bert, who statement 1 only names, shows by the value Ada's statement 2 gives (O-1) and has no
    // card of his own, so his parts stand on her card, named.
    await render(proposal(), (number) => createElement("button", { "data-judge": number }, "Judge"));
    const judged = [...container.querySelectorAll("[data-judge]")].map((control) => control.getAttribute("data-judge"));
    expect(judged.sort()).toEqual(["1", "2", "3"]);
    const card = container.querySelector('[data-judge="1"]')?.closest("li[data-statements]");
    expect(card?.querySelector('[data-judge="2"]')).not.toBeNull();
    expect(card?.textContent).toContain(i18n.t("data.abox.shownByValue", { name: "Bert" }));
  });

  it("draws the statements D serves beside the part of the text that says them, counted as claims, with the Turtle one click away", async () => {
    // Spec: F154 (decided 10:54): the review shows the statements in the regest component the Documents page
    // uses, with the Turtle one click away; F84 H-21: claims are counted, not triples; M4 P2: the web reads D's
    // projection by the statements' source, never their triples.
    await render(proposal());
    expect(getRegest).toHaveBeenCalledWith(
      "fictional-project",
      reference,
      ["fictional-thread#7"],
      false,
      expect.any(AbortSignal),
    );
    expect(container.textContent).toContain("3 statements · 2 individuals");
    const part = container.querySelector('section[aria-label="Paragraph 1"]');
    // The text itself, without the labels of the bars drawn under it (Johannes, 4 Nov 10:46: statements' spans as bars).
    expect(
      [...(part?.querySelectorAll("[data-annotation-source]") ?? [])].map((piece) => piece.textContent).join(""),
    ).toContain("\u{1F600}Ada Bert unmodelled.");
    // Bert, named only, shows by the value Ada's statement gives (O-1): two lines, each once.
    expect(lines()).toHaveLength(2);
    expect(lines().every((line) => part?.contains(line) === true)).toBe(true);
    const turtle = [...container.querySelectorAll("details")].find(
      (element) => element.querySelector("summary")?.textContent === i18n.t("data.abox.technical"),
    );
    expect(turtle?.open).toBe(false);
    expect(turtle?.querySelector("pre")?.textContent).toBe(
      [
        ...new Set(
          served(statements).results.flatMap((result) => result.statements.flatMap((statement) => statement.triples)),
        ),
      ].join("\n"),
    );
  });

  it("draws a proposal's statements apart from accepted ones", async () => {
    // Spec: F154: the regest shows proposed statements, told apart from accepted ones.
    await render(proposal());
    expect(lines().map((line) => line.textContent.includes(i18n.t("sources.document.regest.proposed")))).toEqual([
      true,
      true,
    ]);
    await render(proposal({ accepted: true }));
    expect(lines().some((line) => line.textContent.includes(i18n.t("sources.document.regest.proposed")))).toBe(false);
  });

  it("offers to report a data model gap only from statements D recorded, cited by D's key", async () => {
    // Spec: J-XD1 A (an issue's occurrence is DMW's statement reference), round 4: capture cites only what D recorded,
    // `<result>/statements/<n>`; statements not recorded offer none, even where their entry is known.
    const recorded = "01a24e00-0000-7000-8000-00000000a0a1#7";
    await render(proposal({ sources: [recorded], recordedAs: recorded }));
    const capture = [...container.querySelectorAll("a")].filter(
      (link) => link.textContent === i18n.t("data.abox.addIssue"),
    );
    const cited = capture.map((link) =>
      new URL(link.getAttribute("href") ?? "", "http://dmw.test").searchParams.get(ISSUE_STATEMENT_PARAMETER),
    );
    expect(cited).toContain(`${recorded}/statements/2`);
    // Bert's statement, shown on Ada's card, is cited from there.
    expect(cited).toContain(`${recorded}/statements/1`);
    await render(proposal({ sources: [recorded], recordedAs: null }));
    expect(container.textContent).not.toContain(i18n.t("data.abox.addIssue"));
  });

  it("still shows a statement with no words in the text drawn", async () => {
    // Spec: F154 with W-15: a review shows everything it would accept; evidence may lie in another document, so D
    // serves it on this one without words.
    const elsewhere: FixtureStatement = {
      number: 4,
      says: [
        [`${ENTITY}cleo`, TYPE, PERSON],
        [`${ENTITY}cleo`, LABEL, text("Cleo")],
      ],
    };
    vi.mocked(getRegest).mockResolvedValue(served([...statements, elsewhere]));
    await render(proposal());
    const heading = [...container.querySelectorAll("h4")].find(
      (element) => element.textContent === i18n.t("sources.document.regest.unplaced"),
    );
    expect(heading?.parentElement?.textContent).toContain("Cleo");
    expect(container.querySelector('section[aria-label="Paragraph 1"]')?.textContent).not.toContain("Cleo");
  });

  it("asks D for a vita assembled from its parts as one result", async () => {
    // Spec: W-14 via D (orchestrator, 7 Dec: A): a vita's parts are served as the one result their assembly makes.
    await render(proposal({ document: reference, sources: ["unit-a#3", "unit-b#5"], assembled: true }));
    expect(getRegest).toHaveBeenCalledWith(
      "fictional-project",
      reference,
      ["unit-a#3", "unit-b#5"],
      true,
      expect.any(AbortSignal),
    );
  });

  it("loads once for the same sources, however often its caller draws them anew", async () => {
    // Spec: M4 P2: the view asks D again only for other statements; a Run redraws its steps on every message.
    await render(proposal({ sources: ["fictional-thread#7"] }));
    await render(proposal({ sources: ["fictional-thread#7"] }));
    expect(getRegest).toHaveBeenCalledTimes(1);
  });
});
