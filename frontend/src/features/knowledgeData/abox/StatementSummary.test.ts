// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { TermCard } from "../../../api/content/ontologyApi";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import i18n from "../../../i18n";
import { groupIndividuals } from "./aboxViewModel";
import StatementSummary from "./StatementSummary";

// A fictional model in the shape of a factoid ontology and a register's (factoid, event, participation, date
// record, a role and a calendar as model individuals); no real person, source or term.
const FACTOIDS = "http://fictional.example.invalid/factoids#";
const REGISTER = "http://fictional.example.invalid/register#";
const ENTITY = "http://dmw.example.invalid/id/extractions/t1/4/entities/";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const LABEL = "http://www.w3.org/2000/01/rdf-schema#label";
const COMMIT = "c".repeat(40);
const card = (iri: string, kind: TermCard["kind"], de: string, en: string, parents: string[] = []): TermCard => ({
  iri, kind, labels: [{ text: de, language: "de" }, { text: en, language: "en" }], definition: null, parents, domain: [], range: [], module: "module@commit",
});
const CARDS: TermCard[] = [
  card(`${FACTOIDS}Factoid`, "class", "Faktoid", "Factoid"),
  card(`${REGISTER}Event`, "class", "Ereignis", "Event"),
  card(`${REGISTER}Petition`, "class", "Supplik", "Petition", [`${REGISTER}Event`]),
  card(`${FACTOIDS}Participation`, "class", "Teilnahme", "Participation"),
  card(`${FACTOIDS}DateRecord`, "class", "Datumsangabe", "Date record"),
  card(`${FACTOIDS}asserts`, "object_property", "behauptet", "asserts"),
  card(`${REGISTER}hasParticipation`, "object_property", "hat Teilnahme", "has participation"),
  card(`${REGISTER}hasRole`, "object_property", "hat Rolle", "has role"),
  card(`${REGISTER}hasDate`, "object_property", "hat Datum", "has date"),
  card(`${FACTOIDS}inXSDDate`, "datatype_property", "Datum (XSD)", "date (XSD)"),
  card(`${FACTOIDS}hasCalendar`, "object_property", "Kalender", "calendar"),
  card(`${REGISTER}Petitioner`, "individual", "Bittsteller", "Petitioner"),
  card(`${FACTOIDS}julianCalendar`, "individual", "Julianischer Kalender", "Julian calendar"),
];

vi.mock("../../../api/content/ontologyApi", async (original) => ({ ...await original(), listOntologyTerms: () => Promise.resolve({ terms: CARDS }) }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project" }) }));
vi.mock("../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children) }));

const line = (subject: string, predicate: string, object: string) => `<${ENTITY}${subject}> <${predicate}> ${object} .`;
const factoid: InstanceStatement = {
  number: 1, iri: "", note: "",
  evidence: [{ segment: "d1@aaa#head", segmentIri: "", start: 0, end: 20, quote: "supplicat Ortwinus" }],
  triples: [
    line("f1", TYPE, `<${FACTOIDS}Factoid>`),
    line("f1", `${FACTOIDS}asserts`, `<${ENTITY}petition>`),
    line("petition", TYPE, `<${REGISTER}Event>`),
    line("petition", TYPE, `<${REGISTER}Petition>`),
    line("petition", `${REGISTER}hasParticipation`, `<${ENTITY}p1>`),
    line("petition", `${REGISTER}hasDate`, `<${ENTITY}d1>`),
    // A property the model doesn't list here: kept, by its own name.
    line("petition", `${REGISTER}unlistedDetail`, '"de gratia speciali"'),
    line("p1", TYPE, `<${FACTOIDS}Participation>`),
    line("p1", `${REGISTER}hasRole`, `<${REGISTER}Petitioner>`),
    line("d1", TYPE, `<${FACTOIDS}DateRecord>`),
    line("d1", `${FACTOIDS}inXSDDate`, '"1452-03-01"^^<http://www.w3.org/2001/XMLSchema#date>'),
    line("d1", `${FACTOIDS}hasCalendar`, `<${FACTOIDS}julianCalendar>`),
    line("ortwin", TYPE, `<${REGISTER}UnlistedClass>`),
    line("ortwin", LABEL, '"Ortwin Fabelmann"@de'),
  ],
};

it("draws any statement of the pinned model with the model's labels in the reader's language, and drops none", async () => {
  // Spec: Johannes, 3 Nov 15:29: "full integration of the regest viewer … applicable for ontological statements":
  // factoids, events, participations and date records show with their ontology labels, in the viewer's language,
  // from the model the data was written against; nothing per class, and a term the view doesn't know is kept.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("de");
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(StatementSummary, { statement: factoid, individuals: groupIndividuals([factoid], "de"), modelCommit: COMMIT }));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const text = container.textContent;
    for (const label of ["Faktoid", "behauptet", "Supplik", "hat Teilnahme", "hat Datum", "Teilnahme", "hat Rolle", "Bittsteller", "Datumsangabe", "Datum (XSD)", "1452-03-01", "Kalender", "Julianischer Kalender"]) {
      expect(text).toContain(label);
    }
    // The most specific class only: a Petition, not also an Event.
    expect(text).not.toContain("Ereignis");
    // Not in the model's listing: still shown, by the end of its IRI.
    expect(text).toContain("unlistedDetail");
    expect(text).toContain("de gratia speciali");
    expect(text).toContain("UnlistedClass");
    expect(text).toContain("Ortwin Fabelmann");
    // Every property of every individual has its row.
    expect(container.querySelectorAll("dt")).toHaveLength(7);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    await i18n.changeLanguage("en");
  }
});
