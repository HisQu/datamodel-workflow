import { expect, it } from "vitest";
import { clauseLinks, type ClauseReading, withoutReadClauses } from "./clauseReadings";
import type { PlacedStatement } from "./regestParts";
import type { Individual, ShownStatement, StatementDescription } from "../statements/statementModel";
import "regest-view-host";

// Spec: Daniel's clause (contract of 25 Nov): a clause read as a whole is a row of the statement that has it, naming its
// members, and each member says which clause it is part of; link rows in both directions, never nested, nothing twice;
// a clause names its statements as a list, with commas, as his page does (review of 25 Nov).
it("links a clause's owner to its members and each member back to its owner", () => {
  const reading = { line: { shown: { key: "r#20", statement: { evidence: [] } } }, clause: { iri: "<clause>" }, owners: ["r#1"], members: ["r#3", "r#4"] } as unknown as ClauseReading;
  const links = clauseLinks([reading], () => "Non-Obstanz", { partOf: "Teil von", of: "von" });
  expect(links.get("r#1")).toEqual([{ label: "Non-Obstanz", lead: "", targets: ["r#3", "r#4"], listed: true, words: [] }]);
  expect(links.get("r#3")).toEqual([{ label: "Teil von", lead: "Non-Obstanz von", targets: ["r#1"], listed: true }]);
  expect(links.get("r#4")).toEqual(links.get("r#3"));
  expect(links.has("r#20")).toBe(false);
});

it("gives the owner's clause row the clause's own words, in text order", () => {
  // Spec: ALIGNMENT row 37: Daniel's Non-Obstanz row ends with the clause's Latin ("n. o. can. et maiore preb. ...") so a
  // reader can check on the card which holdings the act sets aside. Fictional words.
  const evidence = [{ start: 30, end: 41, quote: "et vic. ibid" }, { start: 5, end: 20, quote: "n. o. can. Sonst" }];
  const reading = { line: { shown: { key: "r#20", statement: { evidence } } }, clause: { iri: "<clause>" }, owners: ["r#1"], members: ["r#3"] } as unknown as ClauseReading;
  expect(clauseLinks([reading], () => "Non-Obstanz", { partOf: "Teil von", of: "von" }).get("r#1")?.[0]?.words).toEqual(["n. o. can. Sonst", "et vic. ibid"]);
});

it("shows a clause read as a whole once: its owner's card drops the clause row that its link row says again", () => {
  // Spec: ALIGNMENT row 5 (S2, "once"); conformance diff of 19 Dec: on 7 of 36 vitae the owner's card held the clause as
  // a row and as its link row. A clause whose passage reads no statement, or a line that owns none, keeps its row.
  const individual = (name: string): Individual => ({ iri: `<${name}>`, name: null, words: null, classes: [] });
  const row = (property: string, ...values: string[]) => ({ property, values: values.map((name) => ({ kind: "individual" as const, individual: individual(name) })) });
  const said: StatementDescription[] = [
    { individual: individual("f1"), rows: [row("asserts", "e1")] },
    { individual: individual("e1"), rows: [row("participation", "p1"), row("clause", "c1")] },
    { individual: individual("c1"), rows: [row("notwithstanding", "s3")] },
    { individual: individual("p1"), rows: [row("actor", "fabel")] },
  ];
  const line = (key: string) => ({ shown: { key }, layout: { said, evidence: [] }, absorbed: [] }) as unknown as ShownStatement<PlacedStatement>;
  const reading = (members: string[]) => ({ clause: individual("c1"), owners: ["r#1"], members }) as unknown as ClauseReading;
  const shownOf = (shown: ShownStatement<PlacedStatement>) => shown.layout.said.map((description) => [description.individual.iri, description.rows.map((each) => each.property)]);
  expect(shownOf(withoutReadClauses(line("r#1"), [reading(["r#3"])], "clause"))).toEqual([["<f1>", ["asserts"]], ["<e1>", ["participation"]], ["<p1>", ["actor"]]]);
  expect(shownOf(withoutReadClauses(line("r#1"), [reading([])], "clause"))).toEqual(shownOf(line("r#1")));
  expect(shownOf(withoutReadClauses(line("r#2"), [reading(["r#3"])], "clause"))).toEqual(shownOf(line("r#2")));
});
