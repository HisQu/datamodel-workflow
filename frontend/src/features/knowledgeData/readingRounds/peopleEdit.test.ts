import { describe, expect, it } from "vitest";
import type { ReadingRound, RoundDocument } from "../../../api/knowledgeData/readingRoundsApi";
import { roundPeopleChange } from "./peopleEdit";

const document = (...readers: string[]): RoundDocument => ({
  document: "d@v1",
  sources: ["run#1"],
  assembled: false,
  readers,
});
const round: ReadingRound = {
  roundId: "r",
  projectId: "p",
  title: "",
  leads: ["lena"],
  annotators: ["ada", "bo"],
  documents: [document("ada", "bo"), document("bo")],
  errorTypes: "e@v1",
  commentRequiredFor: [],
  slotTypes: "s@v1",
  open: true,
  blind: true,
  sees: "all",
  judged: [],
  units: [],
  parts: [],
  erased: [],
  mayDelete: false,
  holdsRight: false,
};

describe("a lead's change of who takes part (issue #288)", () => {
  it("has a new reader read every document, and one removed read none", () => {
    expect(roundPeopleChange(round, { kind: "addReader", userId: "cy" }).readers).toEqual([
      ["ada", "bo", "cy"],
      ["bo", "cy"],
    ]);
    expect(roundPeopleChange(round, { kind: "removeReader", userId: "bo" }).readers).toEqual([["ada"], []]);
  });

  it("gives or takes one document, leaving the others and their order as they are", () => {
    expect(roundPeopleChange(round, { kind: "setReads", userId: "ada", document: 1, reads: true }).readers).toEqual([
      ["ada", "bo"],
      ["bo", "ada"],
    ]);
    expect(roundPeopleChange(round, { kind: "setReads", userId: "bo", document: 0, reads: false }).readers).toEqual([
      ["ada"],
      ["bo"],
    ]);
  });

  // Spec: knowledge-data.md, "The documents of an open round" (PRV-184).
  it("takes a document out by taking every reader off, and puts it back for everyone who reads in the round", () => {
    expect(roundPeopleChange(round, { kind: "takeOut", document: 0 })).toEqual({
      leads: ["lena"],
      readers: [[], ["bo"]],
    });
    const out = { ...round, documents: [document(), document("bo"), document("ada")] };
    expect(roundPeopleChange(out, { kind: "putBack", document: 0 }).readers).toEqual([["ada", "bo"], ["bo"], ["ada"]]);
  });

  it("hands a new reader no document that is out of the reading, but all while nobody reads any", () => {
    const out = { ...round, documents: [document(), document("bo")] };
    expect(roundPeopleChange(out, { kind: "addReader", userId: "cy" }).readers).toEqual([[], ["bo", "cy"]]);
    const waiting = { ...round, annotators: [], documents: [document(), document()] };
    expect(roundPeopleChange(waiting, { kind: "addReader", userId: "cy" }).readers).toEqual([["cy"], ["cy"]]);
  });

  it("adds and removes leads without touching the readers", () => {
    const added = roundPeopleChange(round, { kind: "addLead", userId: "dora" });
    expect(added).toEqual({ leads: ["lena", "dora"], readers: [["ada", "bo"], ["bo"]] });
    expect(
      roundPeopleChange({ ...round, leads: ["lena", "dora"] }, { kind: "removeLead", userId: "lena" }).leads,
    ).toEqual(["dora"]);
  });
});
