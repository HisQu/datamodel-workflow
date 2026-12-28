// Spec: opening a reading round from the form (the owner, 15 Dec: "i asked for a functional user
// interface"). Each ticked document is read by its newest result per part unless the lead chooses
// another; a document read through several parts' results is a vita, read as one; the last round
// the person led gives the lists and the comment rule; what keeps the round from opening is named.
import { describe, expect, it } from "vitest";
import type { DocumentResult } from "../../../../api/knowledgeData/lensDecoders";
import type { ReadingRound } from "../../../../api/knowledgeData/readingRoundsApi";
import {
  alreadyInRound,
  classesByKind,
  fromRuns,
  readFromSeveralParts,
  lastRoundChoices,
  documentsToRead,
  openingBlocks,
  readOn,
  readResults,
  roundOpening,
  type OpeningChoices,
  type TickedDocument,
} from "./roundOpening";

const result = (source: string, subject: string | null, more: Partial<DocumentResult> = {}): DocumentResult => ({
  source,
  iri: "",
  state: "proposed",
  kind: "instance_data",
  document: "ortwin@v1",
  labelList: null,
  statements: 3,
  generation: "agent_turn",
  recordedAt: "2026-12-14T09:00:00Z",
  review: null,
  subject,
  processSchema: null,
  madeBy: "rita",
  documents: [],
  runTitle: null,
  annotationSet: null,
  ...more,
});
const ticked = (results: readonly DocumentResult[], more: Partial<TickedDocument> = {}): TickedDocument => ({
  name: "1/1",
  results,
  chosen: new Map(),
  leftOut: new Set(),
  ...more,
});
// Newest first, as the server lists a document's results: two Runs on regest 1, one on regest 2.
const ORTWIN = [
  result("run-b#4", "ortwin@v1#subentry.1"),
  result("run-a#2", "ortwin@v1#subentry.1"),
  result("run-a#3", "ortwin@v1#subentry.2"),
];

describe("the results a ticked document is read by", () => {
  it("reads each part's newest result, and the one the lead chose instead", () => {
    expect(readResults(ticked(ORTWIN)).map((read) => read.source)).toEqual(["run-b#4", "run-a#3"]);
    const chosen = ticked(ORTWIN, { chosen: new Map([["ortwin@v1#subentry.1", "run-a#2"]]) });
    expect(readResults(chosen).map((read) => read.source)).toEqual(["run-a#2", "run-a#3"]);
  });

  it("is a vita while two parts are read, and a single document once a part is left out", () => {
    expect(readFromSeveralParts(ticked(ORTWIN))).toBe(true);
    expect(readFromSeveralParts(ticked(ORTWIN, { leftOut: new Set(["ortwin@v1#subentry.2"]) }))).toBe(false);
  });

  it("never reads annotations or a rejected result", () => {
    const results = [
      result("run-c#1", null, { state: "rejected" }),
      result("run-c#2", null, { kind: "annotations" }),
      result("run-c#3", null),
    ];
    expect(readResults(ticked(results)).map((read) => read.source)).toEqual(["run-c#3"]);
  });
});

const CHOICES: OpeningChoices = {
  title: "Main round",
  documents: new Map([
    ["ortwin", ticked(ORTWIN)],
    ["berta", ticked([result("run-d#1", "berta@v1#subentry.1", { document: "berta@v1" })])],
  ]),
  readers: new Set(["rita", "clara"]),
  errorTypes: "errors@v2",
  slotTypes: "slots@v2",
  commentRequiredFor: new Set(["x0"]),
  blind: true,
};

describe("a document added to a round that has it (PRV-184)", () => {
  const there = (document: string, ...sources: string[]) =>
    ({
      documents: [
        { number: 1, document, sources, assembled: sources.length > 1, readers: [], part: document, progress: null },
      ],
    }) as Partial<ReadingRound>;
  it("is named only where the round reads it by the same results, whatever their order", () => {
    const named = (round: Partial<ReadingRound>) => alreadyInRound(round as ReadingRound, CHOICES.documents);
    expect(named(there("ortwin@v1", "run-a#3", "run-b#4"))).toEqual(["1/1"]);
    expect(named(there("ortwin@v1", "run-a#2", "run-a#3"))).toEqual([]);
    expect(named(there("ortwin@v1", "run-b#4"))).toEqual([]);
    expect(named(there("other@v1", "run-a#3", "run-b#4"))).toEqual([]);
  });

  it("is told apart from another document the same result covers, and named to the server", () => {
    const covers = result("run-e#1", null, { document: "ada@v1", documents: ["ada@v1", "bea@v2"] });
    const bea = new Map([["bea", ticked([covers].map(readOn("bea")))]]);
    expect(alreadyInRound(there("ada@v1", "run-e#1") as ReadingRound, bea)).toEqual([]);
    expect(documentsToRead(bea)).toEqual([{ sources: ["run-e#1"], document: "bea@v2" }]);
  });
});

describe("opening the round", () => {
  it("sends a vita as one document with its parts' results, and a single result as it is", () => {
    const opening = roundOpening(CHOICES);
    expect(opening.documents).toEqual([
      { sources: ["run-b#4", "run-a#3"], document: "ortwin@v1", assembled: true },
      { sources: ["run-d#1"], document: "berta@v1" },
    ]);
    expect(opening).toMatchObject({
      annotators: ["rita", "clara"],
      errorTypes: "errors@v2",
      commentRequiredFor: ["x0"],
      slotTypes: "slots@v2",
      blind: true,
    });
  });

  it("names what keeps it from opening", () => {
    expect(openingBlocks(CHOICES)).toEqual([]);
    const empty: OpeningChoices = {
      ...CHOICES,
      title: " ",
      documents: new Map(),
      readers: new Set(),
      errorTypes: null,
      slotTypes: null,
    };
    expect(openingBlocks(empty)).toEqual(["title", "documents", "errorTypes", "slotTypes"]);
    expect(openingBlocks({ ...CHOICES, documents: new Map([["ortwin", ticked([])]]) })).toEqual(["unread"]);
    expect(openingBlocks({ ...CHOICES, documents: new Map([["ortwin", { ...ticked([]), results: null }]]) })).toEqual([
      "loading",
    ]);
  });
});

describe("what a new round starts with", () => {
  const round = (lead: string, errorTypes: string): ReadingRound => ({
    roundId: lead,
    projectId: "p",
    title: "",
    leads: [lead],
    annotators: [],
    documents: [],
    errorTypes,
    commentRequiredFor: ["c7"],
    slotTypes: "slots@v1",
    open: true,
    blind: true,
    sees: "all",
    mayDelete: false,
    holdsRight: false,
  });

  it("takes the lists and the comment rule of the newest round the person led", () => {
    expect(
      lastRoundChoices([round("clara", "other@v1"), round("ada", "errors@v1"), round("ada", "older@v1")], "ada"),
    ).toEqual({ errorItem: "errors", slotItem: "slots", commentRequiredFor: new Set(["c7"]) });
    expect(lastRoundChoices([round("clara", "other@v1")], "ada")).toBeNull();
  });
});

describe("a round opened from Runs", () => {
  it("ticks each document the Runs' results read, each part by those Runs' newest result, and names the Runs that brought none", () => {
    // Oldest first, as the server lists the Runs' results; run-z was not ticked, run-c's result was rejected.
    const listed = [
      result("run-a#2", "ortwin@v1#subentry.1"),
      result("run-a#3", "ortwin@v1#subentry.2"),
      result("run-b#4", "ortwin@v1#subentry.1"),
      result("run-z#5", "berta@v1#subentry.1", { document: "berta@v1" }),
      result("run-c#6", "berta@v1#subentry.1", { document: "berta@v1", state: "rejected" }),
    ];
    const brought = fromRuns(["run-a", "run-b", "run-c", "run-d"], listed);
    expect([...brought.documents.keys()]).toEqual(["ortwin"]);
    expect(brought.documents.get("ortwin")?.chosen).toEqual(
      new Map([
        ["ortwin@v1#subentry.1", "run-b#4"],
        ["ortwin@v1#subentry.2", "run-a#3"],
      ]),
    );
    expect(brought.without).toEqual(["run-c", "run-d"]);
  });
});

describe("what a chosen list's classes attach to", () => {
  it("counts the classes per term, and those that attach to none as applying to anything", () => {
    const terms = new Map([
      ["e1", ["ex:Entity"]],
      ["e2", ["ex:Entity"]],
      ["c1", ["ex:Act"]],
      ["m1", ["ex:Entity", "ex:Act"]],
      ["x0", []],
    ]);
    expect(classesByKind(terms)).toEqual(
      new Map([
        ["ex:Entity", 3],
        ["ex:Act", 2],
        ["", 1],
      ]),
    );
  });
});
