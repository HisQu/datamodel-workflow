import { describe, expect, it } from "vitest";
import { appPaths, ISSUE_QUOTE_PARAMETER, ISSUE_STATEMENT_PARAMETER } from "../../shared/routing/appPaths";
import { MAXIMUM_QUOTE_LENGTH, modellingIssueOf, resultOfStatement, statementOccurrence } from "./workItemsApi";

const STATEMENT = "01a24dac-0672-729a-bb35-16d38fb28698#4/r1/statements/3";

describe("modelling issues (J-XD1)", () => {
  it("read the stored payload, with a resolution only once one is saved", () => {
    const resolved = { problem: "No fictional office class.", occurrences: [{ statement: STATEMENT, quote: "invented office" }], cqs: [], resolution: { reason: "Modelled.", evidence: ["a@b"] } };
    expect(modellingIssueOf(resolved)).toEqual(resolved);
    expect(modellingIssueOf({ problem: "Open.", occurrences: [] })).toEqual({ problem: "Open.", occurrences: [], cqs: [] });
  });

  it("read an explicit null resolution as an open issue, as the server stores it", () => {
    expect(modellingIssueOf({ problem: "Open.", occurrences: [], cqs: [], resolution: null })).toEqual({ problem: "Open.", occurrences: [], cqs: [] });
  });

  it("cite a recorded result's statement by the server's reference and keep its revision", () => {
    const occurrence = statementOccurrence("01a24dac-0672-729a-bb35-16d38fb28698#4/r1", 3, ["invented", "office"]);
    expect(occurrence).toEqual({ statement: STATEMENT, quote: "invented … office" });
    expect(resultOfStatement(occurrence.statement)).toBe("01a24dac-0672-729a-bb35-16d38fb28698#4/r1");
  });

  it("cut a statement's words to the quote the server accepts", () => {
    const { quote } = statementOccurrence("01a24dac-0672-729a-bb35-16d38fb28698#4", 1, ["a".repeat(1200), "b".repeat(900)]);
    expect(quote?.length).toBe(MAXIMUM_QUOTE_LENGTH);
  });

  it("fall back to the JSON editor for content that is no issue", () => {
    expect(modellingIssueOf({ occurrences: [] })).toBeNull();
    expect(modellingIssueOf({ problem: "x", occurrences: [{ quote: "no statement" }] })).toBeNull();
  });

  it("start from a statement through the artifact form's address", () => {
    const address = new URL(appPaths.newArtifact({ statement: STATEMENT, quote: "invented office" }), "http://dmw.test");
    expect(address.pathname).toBe(appPaths.newArtifact());
    expect(address.searchParams.get(ISSUE_STATEMENT_PARAMETER)).toBe(STATEMENT);
    expect(address.searchParams.get(ISSUE_QUOTE_PARAMETER)).toBe("invented office");
  });
});
