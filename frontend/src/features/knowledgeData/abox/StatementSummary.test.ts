// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { TermCard } from "../../../api/content/ontologyApi";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import i18n from "../../../i18n";
import { groupIndividuals } from "./aboxViewModel";
import StatementSummary from "./StatementSummary";

// A fictional model in the shape of FCO and RGO (factoid, event, participation, date record, a role and a
// calendar as model individuals); no real person, source or term.
const FCO = "http://fictional.example.invalid/fco#";
const RGO = "http://fictional.example.invalid/rgo#";
const ENTITY = "http://dmw.example.invalid/id/extractions/t1/4/entities/";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const LABEL = "http://www.w3.org/2000/01/rdf-schema#label";
const COMMIT = "c".repeat(40);
const card = (iri: string, kind: TermCard["kind"], de: string, en: string, parents: string[] = []): TermCard => ({
  iri, kind, labels: [{ text: de, language: "de" }, { text: en, language: "en" }], definition: null, parents, domain: [], range: [], module: "module@commit",
});
const CARDS: TermCard[] = [
  card(`${FCO}Factoid`, "class", "Faktoid", "Factoid"),
  card(`${RGO}Event`, "class", "Ereignis", "Event"),
  card(`${RGO}Petition`, "class", "Supplik", "Petition", [`${RGO}Event`]),
  card(`${FCO}Participation`, "class", "Teilnahme", "Participation"),
  card(`${FCO}DateRecord`, "class", "Datumsangabe", "Date record"),
  card(`${FCO}asserts`, "object_property", "behauptet", "asserts"),
  card(`${RGO}hasParticipation`, "object_property", "hat Teilnahme", "has participation"),
  card(`${RGO}hasRole`, "object_property", "hat Rolle", "has role"),
  card(`${RGO}hasDate`, "object_property", "hat Datum", "has date"),
  card(`${FCO}inXSDDate`, "datatype_property", "Datum (XSD)", "date (XSD)"),
  card(`${FCO}hasCalendar`, "object_property", "Kalender", "calendar"),
  card(`${RGO}Petitioner`, "individual", "Bittsteller", "Petitioner"),
  card(`${FCO}julianCalendar`, "individual", "Julianischer Kalender", "Julian calendar"),
];

vi.mock("../../../api/content/ontologyApi", () => ({ listOntologyTerms: vi.fn(() => Promise.resolve({ terms: CARDS })) }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project" }) }));
vi.mock("../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children) }));

const line = (subject: string, predicate: string, object: string) => `<${ENTITY}${subject}> <${predicate}> ${object} .`;
const factoid: InstanceStatement = {
  number: 1, iri: "", note: "",
  evidence: [{ segment: "d1@aaa#head", segmentIri: "", start: 0, end: 20, quote: "supplicat Ortwinus" }],
  triples: [
    line("f1", TYPE, `<${FCO}Factoid>`),
    line("f1", `${FCO}asserts`, `<${ENTITY}petition>`),
    line("petition", TYPE, `<${RGO}Event>`),
    line("petition", TYPE, `<${RGO}Petition>`),
    line("petition", `${RGO}hasParticipation`, `<${ENTITY}p1>`),
    line("petition", `${RGO}hasDate`, `<${ENTITY}d1>`),
    // A property the model doesn't list here: kept, by its own name.
    line("petition", `${RGO}unlistedDetail`, '"de gratia speciali"'),
    line("p1", TYPE, `<${FCO}Participation>`),
    line("p1", `${RGO}hasRole`, `<${RGO}Petitioner>`),
    line("d1", TYPE, `<${FCO}DateRecord>`),
    line("d1", `${FCO}inXSDDate`, '"1452-03-01"^^<http://www.w3.org/2001/XMLSchema#date>'),
    line("d1", `${FCO}hasCalendar`, `<${FCO}julianCalendar>`),
    line("ortwin", TYPE, `<${RGO}UnlistedClass>`),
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
