import { expect, it } from "vitest";
import { regestParts } from "./regestParts";
import { type DocumentSegment } from "../host";
import { servedRegest } from "../testing/servedRegest";
import "regest-view-host";

// A fictional register entry; no real person or source.
const segments: DocumentSegment[] = [
  { segmentPath: "head", segmentType: "head", text: "Ortwin Fabelmann, cleric of Sonstwo.", start: 0, end: 37 },
  { segmentPath: "subentry.1", segmentType: "subentry", text: "Provided to the altar of Nirgendheim.", start: 37, end: 75 },
  { segmentPath: "subentry.2", segmentType: "subentry", text: "Nothing more.", start: 75, end: 88 },
];
const statement = (number: number, spans: [number, number, string][]) => ({ number, says: [], words: spans.map(([start, end, quote]) => ({ start, end, quote })) });
const served = (source: string, accepted: boolean, statements: ReturnType<typeof statement>[]) => servedRegest([{ source, model: "c1@commit1", statements }]).results.map((result) => ({ ...result, accepted }));

it("places each accepted statement in the part that holds most of its words, in reading order, and only parts with statements", () => {
  // Spec: F94 / F64: a regest shows what was added when there is something; Daniel's viewer
  // lists a source text's statements in reading order.
  const { parts } = regestParts(segments, served("t1#4", true, [
    statement(1, [[50, 74, "altar of Nirgendheim"]]),
    statement(2, [[37, 45, "Provided"], [50, 55, "altar"]]),
    statement(3, [[0, 16, "Ortwin Fabelmann"]]),
  ]));
  expect([...parts.keys()]).toEqual(["head", "subentry.1"]);
  expect(parts.get("subentry.1")?.map((placed) => placed.key)).toEqual(["t1#4#2", "t1#4#1"]);
  expect(parts.get("subentry.1")?.[0]).toMatchObject({ source: "t1#4", modelCommit: "commit1", accepted: true });
});

it("keeps a proposal's statements told apart, and lists one with no words in this text instead of placing it by offsets of another", () => {
  // Spec: F154 (3 Nov, decided 10:54): the review shows the proposed statements in the regest, told apart from
  // accepted ones; a review shows everything it would accept. Evidence is anchored per document (W-15): D serves
  // only the words placed in this text, so one whose words are in another document comes with none here.
  const { parts, unplaced } = regestParts(segments, served("t2#9", false, [
    statement(1, [[0, 16, "Ortwin Fabelmann"]]),
    statement(2, []),
  ]));
  expect(parts.get("head")?.map((placed) => [placed.key, placed.accepted])).toEqual([["t2#9#1", false]]);
  expect(unplaced.map((placed) => placed.key)).toEqual(["t2#9#2"]);
});
