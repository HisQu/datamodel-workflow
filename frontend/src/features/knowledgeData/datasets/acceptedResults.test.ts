import { expect, it } from "vitest";
import type { ExtractionSummary } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { acceptedChoices } from "./acceptedResults";

const summary = (source: string): ExtractionSummary => ({
  source,
  iri: "urn:fictional",
  state: "accepted",
  kind: "instance_data",
  document: "fiction@v",
  labelList: null,
  statements: 1,
  generation: "human_review",
  review: null,
  subject: null,
  processSchema: null,
  madeBy: "fictional-person",
  recordedAt: "2026-10-25T12:00:00Z",
});

it("defaults to the accepted head of each lineage, independently of list order", () => {
  // Spec: M3-9-C14 says select one current accepted head per lineage and explain replacement.
  const summaries = [summary("old#9/r2"), summary("head#3"), summary("independent#1")];
  const choices = acceptedChoices(summaries, [
    { source: "old#9/r2", lineage: { acceptedHead: "head#3", pending: [] }, superseded: [] },
    { source: "head#3", lineage: { acceptedHead: "head#3", pending: [] }, superseded: ["old#9"] },
    { source: "independent#1", lineage: { acceptedHead: null, pending: [] }, superseded: [] },
  ]);
  expect(choices.filter((choice) => choice.defaultIncluded).map((choice) => choice.source)).toEqual([
    "head#3",
    "independent#1",
  ]);
  expect(choices[1]?.replaces).toEqual(["old#9", "old#9/r2"]);
});

it("selects a carried annotation head instead of its still-accepted original", () => {
  // Spec: C14 covers every accepted revision, including original annotations with no lineage index.
  const summaries = [summary("thread#7"), summary("thread#7/r1")];
  const choices = acceptedChoices(summaries, [
    { source: "thread#7", lineage: { acceptedHead: null, pending: [] }, superseded: [] },
    { source: "thread#7/r1", lineage: { acceptedHead: "thread#7/r1", pending: [] }, superseded: [] },
  ]);
  expect(choices.map((choice) => choice.defaultIncluded)).toEqual([false, true]);
  expect(choices[1]?.replaces).toEqual(["thread#7"]);
});
