import { expect, it } from "vitest";
import { nameInDocument, partFacts, regestSummary } from "./regestFacts";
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
  expect(facts.get("subentry.1")?.dates[0]?.[0]?.text).toBe("26 Aug 1455");
  expect(facts.get("subentry.1")?.archive).toEqual({ text: "S 484 184vs.", property: `${M}inArchive` });
  expect(partFacts(new Map([["subentry.1", [regestLine]]]), NO_VIEW_PROFILE, parents, "en").size).toBe(0);
});

it("follows the profile's citation path to a text's dates and archive references, and reads its own rows as before", () => {
  // Spec: the view's README (the profile's `texts.citation_path`) and Daniel's viewer (date_groups, source_date): data
  // that puts a regest's dates and Fundstellen on its source citations (rule 2.9) heads its text as data that puts them
  // on the text. Each citation's days are alternatives ("or"); the citations are listed in natural order (RGO 0.17's example, V
  // 01099/1: "25. mart. 37 S 344 239vs" and "5. apr. 1437 S 333 271v"); each Fundstelle once.
  const day = (iri: string, year: string) => [{ individual: individual(iri, [`${M}DateRecord`]), rows: [{ property: `${M}year`, values: [text(year)] }] }];
  const holder = (iri: string, dates: string[], archives: Individual[]) => ({ individual: individual(iri, [`${M}Citation`]), rows: [
    { property: `${M}dateRecord`, values: dates.map((each) => ({ kind: "individual" as const, individual: individual(each, [`${M}DateRecord`]) })) },
    { property: `${M}inArchive`, values: archives.map((each) => ({ kind: "individual" as const, individual: each })) },
  ] });
  const otherArchive = individual("urn:archive2", [`${M}Unit`], "L 174 277v");
  const cited = line("r#7", true, [holder("urn:citation10", ["urn:d1437"], [archive]), holder("urn:citation2", ["urn:d1413a", "urn:d1413b"], [otherArchive, archive]), ...day("urn:d1437", "1437"), ...day("urn:d1413a", "1413"), ...day("urn:d1413b", "1414")], [
    { individual: regest, rows: [{ property: `${M}cites`, values: [{ kind: "individual", individual: individual("urn:citation10", [`${M}Citation`]) }, { kind: "individual", individual: individual("urn:citation2", [`${M}Citation`]) }] }] },
  ]);
  const withPath: AboxViewProfile = { ...profile, texts: { classes: [`${M}StructuralElement`], date: new Set([`${M}dateRecord`]), archive: new Set([`${M}inArchive`]), citationPath: [`${M}cites`] } };
  const facts = partFacts(new Map([["subentry.1", [cited]]]), withPath, parents, "en").get("subentry.1");
  expect(facts?.dates.map((group) => group.map((each) => each.text))).toEqual([["1413", "1414"], ["1437"]]);
  expect(facts?.archive).toEqual({ text: "L 174 277v, S 484 184vs.", property: `${M}inArchive` });
  expect(regestSummary(1, [], new Map(facts === undefined ? [] : [["subentry.1", facts]])).years).toEqual([1413, 1437]);
  expect(partFacts(new Map([["subentry.1", [cited]]]), profile, parents, "en").get("subentry.1")?.dates ?? []).toEqual([]);
  expect(partFacts(new Map([["subentry.1", [regestLine]]]), withPath, parents, "en").get("subentry.1")?.dates[0]?.[0]?.text).toBe("26 Aug 1455");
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
  expect(facts.get("subentry.1")?.dates[0]?.[0]?.text).toBe("1455");
  expect(facts.get("subentry.1")?.archive?.text).toBe("S 484 184vs.");
});

it("names a text in its document's jumps without what the document's name already says", () => {
  // Spec: the owner, 16 Dec 18:19: "the ui here can be more clean"; IM-RULES: no repeated text. A text's name that
  // starts with the document's name, or with a piece of it such as its key, reads without it; any other stays whole.
  expect(nameInDocument("Register 7/1", "Register 7 \u2014 a vita")).toBe("/1");
  expect(nameInDocument("Reg 4 0099, head", "Vita Reg 4 0099 (Ortwin Fabelmann)")).toBe("head");
  expect(nameInDocument("Reg 4 0099, entry 9", "Vita Reg 4 0099 (Ortwin Fabelmann)")).toBe("entry 9");
  expect(nameInDocument("entry 1", "Vita Reg 4 0099 (Ortwin Fabelmann)")).toBe("entry 1");
  expect(nameInDocument("Elsewhere, entry 2", "Vita Reg 4 0099 (Ortwin Fabelmann)")).toBe("Elsewhere, entry 2");
  expect(nameInDocument("entry 1", null)).toBe("entry 1");
});
