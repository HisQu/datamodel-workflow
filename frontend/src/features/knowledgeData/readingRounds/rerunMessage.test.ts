// Spec (the owner, 15 Dec: "the admins will rerun the one that the reader sends"; "select a type of error
// they identified for each"): the lead's rerun sends the agent every item the reader sent, one per line,
// each under its kind as the round's list names and explains it; an unfinished item is not sent.
import { expect, it } from "vitest";
import type { MissingItem } from "../../../api/knowledgeData/readingRoundsApi";
import type { LabelListNames } from "../../annotation";
import { rerunMessage, takenBy } from "./rerunMessage";

const kinds = {
  listName: "Missing kinds",
  labels: new Map([
    ["o2", "O2"],
    ["o4", "O4"],
  ]),
  descriptions: new Map([["o2", "An office the person held"]]),
  guidelines: new Map(),
  terms: new Map(),
  options: [],
} satisfies LabelListNames;

it("sends each finished item on its own line, under its kind's name and meaning", () => {
  const items: MissingItem[] = [
    { description: "His office is missing.", quote: "cleric of Nirgendwo", place: null, slotType: "o2" },
    { description: "", quote: "in Fabelstadt", place: null, slotType: "o4" },
    { description: "Half written", quote: "", place: null, slotType: "" },
  ];
  expect(rerunMessage("A reader found:", items, kinds).split("\n")).toEqual([
    "A reader found:",
    '- O2 (An office the person held): His office is missing. "cleric of Nirgendwo"',
    '- O4: "in Fabelstadt"',
  ]);
});

it("counts sent items as taken only by the rerun of that very sending", () => {
  const rerun = { reader: "rita", stagedAt: "2026-12-15T10:00:00Z", run: "run-1", result: null, working: true };
  expect(takenBy({ annotator: "rita", stagedAt: "2026-12-15T10:00:00Z" }, [rerun])).toBe(rerun);
  expect(
    takenBy({ annotator: "rita", stagedAt: "2026-12-15T11:00:00Z" }, [rerun]),
    "sent again: waiting anew",
  ).toBeUndefined();
  expect(takenBy({ annotator: "theo", stagedAt: "2026-12-15T10:00:00Z" }, [rerun])).toBeUndefined();
});
