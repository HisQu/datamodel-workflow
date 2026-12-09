import { expect, it } from "vitest";
import { partFacts, regestSummary } from "./regestFacts";
import type { PlacedStatement } from "./regestParts";
import type { ServedStatement } from "../servedView";
import { type AboxViewProfile, type Individual, NO_VIEW_PROFILE, type ShownStatement } from "../statements/statementModel";
import "regest-view-host";

// A fictional register in the shape of a regest's text, its date record and its archive reference; no real term.
const M = "https://example.invalid/fictional#";
const individual = (iri: string, classes: string[], name: string | null = null, words: string | null = null): Individual => ({ iri, name, words, classes });
const text = (value: string) => ({ kind: "text" as const, text: value });
const regest = individual("urn:regest1", [`${M}Regest`]);
const archive = individual("urn:archive1", [`${M}Unit`], null, "S 484 184vs.");
const date = individual("urn:date1", [`${M}DateRecord`]);
const statement: ServedStatement = { number: 1, key: "r#1", note: "", subjects: [], rows: [], evidence: [], anchors: [], triples: [] };
const line = (key: string, accepted: boolean, said: ShownStatement<PlacedStatement>["layout"]["said"], evidence: ShownStatement<PlacedStatement>["layout"]["evidence"] = []): ShownStatement<PlacedStatement> => ({
  shown: { key, source: "r", modelCommit: "c", accepted, statement },
  layout: { said, evidence },
  absorbed: [],
});
const regestLine = line("r#1", true, [{ individual: date, rows: [{ property: `${M}year`, values: [text("1455")] }, { property: `${M}month`, values: [text("--08")] }, { property: `${M}day`, values: [text("---26")] }] }], [
  { individual: regest, rows: [{ property: `${M}dateRecord`, values: [{ kind: "individual", individual: date }] }, { property: `${M}inArchive`, values: [{ kind: "individual", individual: archive }] }] },
]);
const profile: AboxViewProfile = {
  ...NO_VIEW_PROFILE,
  texts: { classes: [`${M}StructuralElement`], date: new Set([`${M}dateRecord`]), archive: new Set([`${M}inArchive`]) },
  dates: { classes: [`${M}DateRecord`], year: `${M}year`, month: `${M}month`, day: `${M}day`, calendar: null, expression: null },
};
const parents = (iri: string) => (iri === `${M}Regest` ? [`${M}StructuralElement`] : []);

it("gives each text its date and archive reference from the profile's texts, through the data model's parents", () => {
  // Spec: Daniel's viewer, the bar (4 Nov; render_source): a text's head carries its date and its archive reference.
  const facts = partFacts(new Map([["subentry.1", [regestLine]]]), profile, parents, "en");
  expect(facts.get("subentry.1")?.date?.text).toBe("26 Aug 1455");
  expect(facts.get("subentry.1")?.archive).toEqual({ text: "S 484 184vs.", property: `${M}inArchive` });
  expect(partFacts(new Map([["subentry.1", [regestLine]]]), NO_VIEW_PROFILE, parents, "en").size).toBe(0);
});

it("follows the profile's citation path to a text's date and archive references, and reads its own rows as before", () => {
  // Spec: the view's README (the profile's `texts.citation_path`): data that puts a regest's date and archive on what it
  // cites its content by (RGO 0.17's source citations, rule 2.9) heads its text as data that puts them on the text.
  const citation = individual("urn:citation1", [`${M}Citation`]);
  const second = individual("urn:citation2", [`${M}Citation`]);
  const otherArchive = individual("urn:archive2", [`${M}Unit`], "L 174 277v");
  const cited = line("r#7", true, [{ individual: citation, rows: [{ property: `${M}dateRecord`, values: [{ kind: "individual", individual: date }] }, { property: `${M}inArchive`, values: [{ kind: "individual", individual: archive }] }] }, { individual: second, rows: [{ property: `${M}inArchive`, values: [{ kind: "individual", individual: otherArchive }] }] }, { individual: date, rows: [{ property: `${M}year`, values: [text("1413")] }] }], [
    { individual: regest, rows: [{ property: `${M}cites`, values: [{ kind: "individual", individual: citation }, { kind: "individual", individual: second }] }] },
  ]);
  const withPath: AboxViewProfile = { ...profile, texts: { classes: [`${M}StructuralElement`], date: new Set([`${M}dateRecord`]), archive: new Set([`${M}inArchive`]), citationPath: [`${M}cites`] } };
  const facts = partFacts(new Map([["subentry.1", [cited]]]), withPath, parents, "en").get("subentry.1");
  expect(facts?.date?.text).toBe("1413");
  expect(facts?.archive).toEqual({ text: "L 174 277v, S 484 184vs.", property: `${M}inArchive` });
  expect(partFacts(new Map([["subentry.1", [cited]]]), profile, parents, "en").get("subentry.1")?.date ?? null).toBeNull();
  expect(partFacts(new Map([["subentry.1", [regestLine]]]), withPath, parents, "en").get("subentry.1")?.date?.text).toBe("26 Aug 1455");
});

it("sums up the regest as Daniel's header does: texts, statements, the years dated, how many accepted", () => {
  // Spec: Daniel's viewer (render_vita's header): "N source texts · dated Y1–Y2 · M statements", with the review status.
  const facts = partFacts(new Map([["subentry.1", [regestLine]]]), profile, parents, "en");
  const statements = [line("r#2", true, []), line("r#3", false, []), line("r#4", true, [])];
  expect(regestSummary(3, statements, facts)).toEqual({ texts: 3, statements: 3, years: [1455, 1455], accepted: 2, proposed: 1 });
  expect(regestSummary(1, [], new Map()).years).toBeNull();
});

it("takes a text's date and its archive reference from different statements of its part", () => {
  // Spec: round 4's render (4 Nov): the data states a regest's date record and its archive location in two
  // statements; the head still shows both, as Daniel's render_source does.
  const dateLine = line("r#5", true, [], [{ individual: regest, rows: [{ property: `${M}dateRecord`, values: [{ kind: "individual", individual: date }] }] }, { individual: date, rows: [{ property: `${M}year`, values: [text("1455")] }] }]);
  const archiveLine = line("r#6", true, [], [{ individual: regest, rows: [{ property: `${M}inArchive`, values: [{ kind: "individual", individual: archive }] }] }]);
  const facts = partFacts(new Map([["subentry.1", [dateLine, archiveLine]]]), profile, parents, "en");
  expect(facts.get("subentry.1")?.date?.text).toBe("1455");
  expect(facts.get("subentry.1")?.archive?.text).toBe("S 484 184vs.");
});
