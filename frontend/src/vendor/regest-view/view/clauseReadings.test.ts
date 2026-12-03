import { expect, it } from "vitest";
import { absorbNamedIndividuals, describeStatement, groupIndividuals, layOutStatement, nestSaid, viewProfileOf, type AboxViewProfile } from "../statements/statementModel";
import { statementCard } from "../statements/statementCard";
import { clauseLinks, clauseReadings, type ClauseReading } from "./clauseReadings";
import type { PlacedStatement } from "./regestParts";
import "regest-view-host";

// Spec: Daniel's clause (contract of 25 Nov): a clause read as a whole is a row of the statement that has it, naming its
// members, and each member says which clause it is part of; link rows in both directions, never nested, nothing twice;
// a clause names its statements as a list, with commas, as his page does (review of 25 Nov).
it("links a clause's owner to its members and each member back to its owner", () => {
  const reading = { line: { shown: { key: "r#20" } }, clause: { iri: "<clause>" }, owners: ["r#1"], members: ["r#3", "r#4"] } as unknown as ClauseReading;
  const links = clauseLinks([reading], () => "Non-Obstanz", { partOf: "Teil von", of: "von" });
  expect(links.get("r#1")).toEqual([{ label: "Non-Obstanz", lead: "", targets: ["r#3", "r#4"], listed: true }]);
  expect(links.get("r#3")).toEqual([{ label: "Teil von", lead: "Non-Obstanz von", targets: ["r#1"], listed: true }]);
  expect(links.get("r#4")).toEqual(links.get("r#3"));
  expect(links.has("r#20")).toBe(false);
});

const E = "https://example.invalid/";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const t = (s: string, p: string, o: string) => `<${E}${s}> <${p.startsWith("http") ? p : E + p}> <${E}${o}> .`;
const PROFILE = viewProfileOf({ schema: "dmw-abox-view/1", content: {
  evidence: { classes: [`${E}Annotation`] },
  statements: { content: [`${E}asserts`], clause: `${E}hasLegalClause` },
  conclusions: { premises: `${E}wasDerivedFrom` },
} }) as AboxViewProfile;

/** The lines of fictional statements, as TextWithStatements lays them out, and its rule for a statement. */
function lines(statements: readonly (readonly string[])[]) {
  const placed: PlacedStatement[] = statements.map((triples, index) => ({ key: `r#${String(index + 1)}`, source: "r", modelCommit: "c", accepted: true,
    statement: { number: index + 1, iri: `${E}s${String(index + 1)}`, note: "", triples, evidence: [] } }));
  const individuals = groupIndividuals(placed.map((item) => item.statement), "de");
  const laidOut = absorbNamedIndividuals(placed, (item) => layOutStatement(describeStatement(item.statement, individuals, () => false, "de"), PROFILE, () => []));
  const isStatement = (line: (typeof laidOut)[number]) => line.layout.said.length > 0 && statementCard(nestSaid(line.layout.said)[0], PROFILE.statements) !== null;
  return clauseReadings(laidOut, isStatement, PROFILE.statements?.clause ?? null, PROFILE.conclusions?.premises ?? null)
    .map((reading) => ({ reading: reading.line.shown.key, clause: reading.clause.iri, owners: reading.owners, members: reading.members }));
}

const OWNER = [t("f1", "asserts", "provision"), t("provision", TYPE, "Provision"), t("provision", "hasLegalClause", "clause")];
const MEMBER = (from: string) => [t("f2", "asserts", "holding"), t("holding", TYPE, "Holding"), t("f2", "wasDerivedFrom", from)];

// Spec: A5 and S2 (document-view.md; Daniel's requirement A5, render_reading): a clause read as a whole is recognised as
// its own reading, linked to the statement that has it and to the statements read within it, so its passage carries a
// labelled mark, never an unlabelled fill (A2). Shapes: DMW's extraction rule 4.4 (an annotation whose body is the
// clause, members drawn from the annotation), and the clause standing for its reading, as an agent may write it.
it("reads the extraction rule's shape: an annotation whose body is the clause", () => {
  const reading = [t("reading", TYPE, "Annotation"), t("reading", "hasBody", "clause"), t("clause", TYPE, "NonObstance")];
  expect(lines([OWNER, reading, MEMBER("reading")])).toEqual([{ reading: "r#2", clause: `<${E}clause>`, owners: ["r#1"], members: ["r#3"] }]);
});

it("reads a clause that stands for its reading, its members drawn from the clause", () => {
  const reading = [t("clause", TYPE, "NonObstance"), t("clause", "notwithstanding", "holding")];
  expect(lines([OWNER, reading, MEMBER("clause")])).toEqual([{ reading: "r#2", clause: `<${E}clause>`, owners: ["r#1"], members: ["r#3"] }]);
});

it("reads nothing as a clause where no statement has one", () => {
  const reading = [t("reading", TYPE, "Annotation"), t("reading", "hasBody", "clause")];
  expect(lines([MEMBER("reading"), reading])).toEqual([]);
});
