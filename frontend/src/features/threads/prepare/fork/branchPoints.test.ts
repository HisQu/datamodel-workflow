import { expect, it } from "vitest";
import { entry, toolRequested } from "../../entries/logFixtures";
import { branchPointsOf } from "./branchPoints";

it("offers each step once, just before its newest attempt, in the order reached", () => {
  const entries = [
    entry(1, { kind: "message", text: "Fictional start", mentions: [] } as never),
    toolRequested(2, "turn-1", "extract"),
    toolRequested(5, "turn-2", "check"),
    toolRequested(8, "turn-3", "extract"),
  ];
  expect(branchPointsOf(entries)).toEqual([
    { stepKey: "check", atEntry: 4 },
    { stepKey: "extract", atEntry: 7 },
  ]);
});

it("offers no point before the first entry", () => {
  expect(branchPointsOf([toolRequested(1, "turn-1", "extract")])).toEqual([]);
});
