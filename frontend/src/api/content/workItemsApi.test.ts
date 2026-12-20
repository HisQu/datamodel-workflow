import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { appPaths, ISSUE_QUOTE_PARAMETER, ISSUE_STATEMENT_PARAMETER } from "../../shared/routing/appPaths";
import {
  isBoardOrIssue,
  MODELLING_ISSUE_SCHEMA,
  missingForResolution,
  modellingIssueOf,
  resultOfStatement,
  statementOccurrence,
  WORK_BOARD_SCHEMA,
} from "./workItemsApi";

const STATEMENT = "01a24dac-0672-729a-bb35-16d38fb28698#4/r1/statements/3";
/** The bound B validates a quote against, read from B itself, so the two cannot drift apart. */
const SERVER_QUOTE_LIMIT = Number(
  /^MAXIMUM_QUOTE_LENGTH: Final = (\d+)$/m.exec(
    fs.readFileSync(
      path.resolve(import.meta.dirname, "../../../../server/src/dmw/content/process/work_items/modelling_issues.py"),
      "utf8",
    ),
  )?.[1],
);

describe("modelling issues (J-XD1)", () => {
  it("read the stored payload, with a resolution only once one is saved", () => {
    const resolved = {
      problem: "No fictional office class.",
      occurrences: [{ statement: STATEMENT, quote: "invented office" }],
      cqs: [],
      resolution: { reason: "Modelled.", evidence: ["a@b"] },
    };
    expect(modellingIssueOf(resolved)).toEqual(resolved);
    expect(modellingIssueOf({ problem: "Open.", occurrences: [] })).toEqual({
      problem: "Open.",
      occurrences: [],
      cqs: [],
    });
  });

  it("cite a recorded result's statement by the server's reference and keep its revision", () => {
    const occurrence = statementOccurrence("01a24dac-0672-729a-bb35-16d38fb28698#4/r1", 3, ["invented", "office"]);
    expect(occurrence).toEqual({ statement: STATEMENT, quote: "invented … office" });
    expect(resultOfStatement(occurrence.statement)).toBe("01a24dac-0672-729a-bb35-16d38fb28698#4/r1");
  });

  it("cut a statement's words to the quote the server accepts, counted and cut by whole characters", () => {
    expect(SERVER_QUOTE_LIMIT).toBeGreaterThan(0);
    const { quote } = statementOccurrence("01a24dac-0672-729a-bb35-16d38fb28698#4", 1, [
      "a".repeat(SERVER_QUOTE_LIMIT - 6),
      "\u{1F600}".repeat(900),
    ]);
    const characters = Array.from(quote ?? "");
    expect(characters).toHaveLength(SERVER_QUOTE_LIMIT);
    expect(characters.at(-2)).toBe("\u{1F600}");
    expect(/\p{Cs}/u.test(quote ?? "")).toBe(false);
  });

  it("hold a started resolution back until it has a reason that is not blank and evidence, as the server requires", () => {
    // Spec: J-XD1 A, round 3 R1-06: the form says what is missing instead of sending a draft the server refuses.
    expect(missingForResolution({ problem: "Open.", occurrences: [], cqs: [] })).toEqual({
      reason: false,
      evidence: false,
    });
    expect(
      missingForResolution({
        problem: "x",
        occurrences: [],
        cqs: [],
        resolution: { reason: " \t", evidence: ["a@b"] },
      }),
    ).toEqual({ reason: true, evidence: false });
    expect(
      missingForResolution({
        problem: "x",
        occurrences: [],
        cqs: [],
        resolution: { reason: "Modelled.", evidence: [] },
      }),
    ).toEqual({ reason: false, evidence: true });
  });

  it("tell a board or an issue from other artifacts, whose pages keep the discussion's own issues", () => {
    expect(
      [WORK_BOARD_SCHEMA, MODELLING_ISSUE_SCHEMA, "dmw-term-glossary/1"].map((schema) => isBoardOrIssue({ schema })),
    ).toEqual([true, true, false]);
    expect(isBoardOrIssue(null)).toBe(false);
  });

  it("fall back to the JSON editor for content that is no issue", () => {
    expect(modellingIssueOf({ occurrences: [] })).toBeNull();
    expect(modellingIssueOf({ problem: "x", occurrences: [{ quote: "no statement" }] })).toBeNull();
    // read an explicit null resolution as an open issue, as the server stores it.
    expect(modellingIssueOf({ problem: "Open.", occurrences: [], cqs: [], resolution: null })).toEqual({
      problem: "Open.",
      occurrences: [],
      cqs: [],
    });
  });

  it("start from a statement through the artifact form's address", () => {
    const address = new URL(
      appPaths.newArtifact({ statement: STATEMENT, quote: "invented office" }),
      "http://dmw.test",
    );
    expect(address.pathname).toBe(appPaths.newArtifact());
    expect(address.searchParams.get(ISSUE_STATEMENT_PARAMETER)).toBe(STATEMENT);
    expect(address.searchParams.get(ISSUE_QUOTE_PARAMETER)).toBe("invented office");
  });
});
