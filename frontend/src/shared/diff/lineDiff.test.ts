import { describe, expect, it } from "vitest";
import { hasChanges, lineDiff, withCollapsedContext } from "./lineDiff";

const kinds = (oldText: string, newText: string) => lineDiff(oldText, newText).map((line) => `${line.kind[0] ?? ""} ${line.text}`);

describe("lineDiff", () => {
  it("marks the lines a prompt change removed and added, keeping the rest", () => {
    const before = "Mark every person.\nUse the label list.\nQuote the entry.";
    const after = "Mark every person.\nMark every office, such as can.\nUse the label list.\nQuote the entry exactly.";
    expect(kinds(before, after)).toEqual([
      "u Mark every person.",
      "a Mark every office, such as can.",
      "u Use the label list.",
      "r Quote the entry.",
      "a Quote the entry exactly.",
    ]);
  });

  it("treats a new or a removed text as all added or all removed", () => {
    expect(kinds("", "One.\nTwo.")).toEqual(["a One.", "a Two."]);
    expect(kinds("One.", "")).toEqual(["r One."]);
  });

  it("ignores line ending differences and finds no change in equal texts", () => {
    expect(hasChanges(lineDiff("One.\r\nTwo.", "One.\nTwo."))).toBe(false);
  });
});

describe("withCollapsedContext", () => {
  it("folds unchanged runs beyond the context around each change", () => {
    const before = ["a", "b", "c", "d", "e", "f", "g"].join("\n");
    const after = ["a", "b", "c", "D", "e", "f", "g"].join("\n");
    const rows = withCollapsedContext(lineDiff(before, after), 1);
    expect(rows.map((row) => (row.kind === "collapsed" ? `… ${String(row.lines.length)}` : `${row.kind[0] ?? ""} ${row.text}`))).toEqual([
      "… 2",
      "u c",
      "r d",
      "a D",
      "u e",
      "… 2",
    ]);
  });
});
