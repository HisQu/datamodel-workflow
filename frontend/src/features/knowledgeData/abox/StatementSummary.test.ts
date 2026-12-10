// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { TermCard } from "../../../api/content/ontologyApi";
import { individualsByView } from "../../../vendor/regest-view/servedView";
import { LABEL, servedRegest, text, TYPE, type FixtureStatement, type Said } from "../../../vendor/regest-view/testing/servedRegest";
import i18n from "../../../i18n";
import { describeStatement, layOutStatement, mentionEntities, NO_VIEW_PROFILE, type AboxViewProfile } from "../../../vendor/regest-view/statements/statementModel";
import { DetailLevelContext, type DetailLevel } from "../../../vendor/regest-view/statements/detailLevel";
import StatementSummary from "../../../vendor/regest-view/statements/StatementSummary";

// A fictional model in the shape of a factoid ontology and a register's (factoid, event, participation, date
// record, a role and a calendar as model individuals); no real person, source or term.
const FACTOIDS = "http://fictional.example.invalid/factoids#";
const REGISTER = "http://fictional.example.invalid/register#";
const ENTITY = "http://dmw.example.invalid/id/extractions/t1/4/entities/";
const COMMIT = "c".repeat(40);
const card = (iri: string, kind: TermCard["kind"], de: string, en: string, parents: string[] = []): TermCard => ({
  iri, kind, labels: [{ text: de, language: "de" }, { text: en, language: "en" }], definition: null, parents, domain: [], range: [], module: "module@commit", deprecated: false, replacedBy: [],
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
// The terms of the version the statements were written against, in their own project (Sol review R3).
const TERMS = new Map(CARDS.map((each) => [each.iri, each]));

vi.mock("../../../api/content/ontologyApi", async (original) => ({ ...await original(), listOntologyTerms: () => Promise.resolve({ terms: CARDS }) }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project" }) }));
vi.mock("../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children) }));

const line = (subject: string, predicate: string, object: Said[2]): Said => [`${ENTITY}${subject}`, predicate, object];
// As the regest lays it out: described by the model version's terms, folded by a project's profile.
// D serves an object the model lists as its term; the rest as individuals. `among`: the statements served with it.
const described = (statement: FixtureStatement, among: readonly FixtureStatement[] = [statement]) => {
  const body = servedRegest([{ source: "t1#4", statements: among }], { terms: Object.fromEntries(CARDS.map((each) => [each.iri, {}])) });
  const served = body.results[0]?.statements.find((each) => each.number === statement.number);
  if (served === undefined) throw new Error("not served");
  return describeStatement(served, individualsByView(body).get(null) ?? new Map());
};
const laidOut = (statement: FixtureStatement, profile: AboxViewProfile) => layOutStatement(described(statement), profile, (iri) => CARDS.find((each) => each.iri === iri)?.parents ?? []);
const factoid: FixtureStatement = {
  number: 1, note: "",
  words: [{ start: 0, end: 20, quote: "supplicat Ortwinus" }],
  says: [
    line("f1", TYPE, `${FACTOIDS}Factoid`),
    line("f1", `${FACTOIDS}asserts`, `${ENTITY}petition`),
    line("petition", TYPE, `${REGISTER}Event`),
    line("petition", TYPE, `${REGISTER}Petition`),
    line("petition", `${REGISTER}hasParticipation`, `${ENTITY}p1`),
    line("petition", `${REGISTER}hasDate`, `${ENTITY}d1`),
    // A property the model doesn't list here: kept, by its own name.
    line("petition", `${REGISTER}unlistedDetail`, text("de gratia speciali")),
    line("p1", TYPE, `${FACTOIDS}Participation`),
    line("p1", `${REGISTER}hasRole`, `${REGISTER}Petitioner`),
    line("d1", TYPE, `${FACTOIDS}DateRecord`),
    line("d1", `${FACTOIDS}inXSDDate`, text("1452-03-01")),
    line("d1", `${FACTOIDS}hasCalendar`, `${FACTOIDS}julianCalendar`),
    line("ortwin", TYPE, `${REGISTER}UnlistedClass`),
    line("ortwin", LABEL, text("Ortwin Fabelmann", "de")),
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
      root.render(createElement(StatementSummary, { layout: laidOut(factoid, NO_VIEW_PROFILE), note: factoid.note ?? "", modelCommit: COMMIT, cards: TERMS, number: null, shape: null }));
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

it("names an individual without a label by the words that say it, on one line, whole on hover", async () => {
  // Spec: the brief, 4 Nov, "no repeated text": on Demo 2's accept step each participation and state was named by its
  // claim's whole passage, again and again beside that passage. The words stay findable, in full, on hover.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const container = document.createElement("div");
  const root = createRoot(container);
  // A place typed, without a label, by another statement, whose words are its only name here.
  const place: FixtureStatement = { ...factoid, number: 2, says: [line("sonstwo", TYPE, `${REGISTER}Event`)], words: [{ start: 0, end: 20, quote: "in eccl. par. de Sonstwo Nirgend. dioc." }] };
  const petition: FixtureStatement = { ...factoid, says: [line("petition", TYPE, `${REGISTER}Petition`), line("petition", `${REGISTER}hasDate`, `${ENTITY}sonstwo`)] };
  const layout = layOutStatement(described(petition, [petition, place]), NO_VIEW_PROFILE, () => []);
  try {
    await act(async () => { root.render(createElement(StatementSummary, { layout, note: "", modelCommit: COMMIT, cards: TERMS, number: null, shape: null })); await Promise.resolve(); });
    const named = [...container.querySelectorAll("dd span[title]")].find((span) => span.textContent === "in eccl. par. de Sonstwo Nirgend. dioc.");
    expect(named?.getAttribute("title")).toBe("in eccl. par. de Sonstwo Nirgend. dioc.");
    expect(named?.className).toContain("truncate");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("shows a line that is only evidence as it is, without a fold or a label of class names of its own", async () => {
  // Spec: usability round 3 (4 Nov), P2, replacing round 1's "name what the card is" ("Evidence: Attestation"): no
  // line named by class names; such lines sit in their part's one evidence fold (PartStatements), shown as they are.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const profile: AboxViewProfile = { evidenceClasses: new Set([`${FACTOIDS}Attestation`]), evidenceProperties: new Set(), statements: null, entities: [], entityLinks: new Set(), conclusions: null, texts: null, dates: null, amounts: null };
  const attestation: FixtureStatement = { ...factoid, says: [line("att", TYPE, `${FACTOIDS}Attestation`), line("att", `${FACTOIDS}attests`, `${ENTITY}ortwin`)] };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(attestation, profile), note: "", modelCommit: COMMIT, cards: TERMS, number: null, shape: null })); await Promise.resolve(); });
    expect(container.querySelector("details")).toBeNull();
    expect(container.textContent).not.toContain("Evidence");
    expect(container.textContent).toContain("attests");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("shows what a statement says open and its evidence closed, with the agent's note in the fold", async () => {
  // Spec: Johannes, 4 Nov 06:51, "clarity and focus"; the brief: the claims first, the evidence on demand
  // (AB-5). The agent's note is its reasoning, not what the data says: it folds with the evidence, on a statement
  // that only names someone and on one that says something alike (usability round 4, P2, replacing round 1's "a note
  // on what a statement says stays beside it"). Every note can still be read (F154).
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const profile: AboxViewProfile = { evidenceClasses: new Set([`${FACTOIDS}Attestation`]), evidenceProperties: new Set(), statements: null, entities: [], entityLinks: new Set(), conclusions: null, texts: null, dates: null, amounts: null };
  const named: FixtureStatement = {
    ...factoid,
    note: "Attested once in the head.",
    says: [line("ortwin", TYPE, `${REGISTER}Person`), line("ortwin", LABEL, text("Ortwin Fabelmann")), line("att", TYPE, `${FACTOIDS}Attestation`), line("att", `${FACTOIDS}attests`, `${ENTITY}ortwin`)],
  };
  const claimed: FixtureStatement = { ...factoid, note: "The petition is granted.", says: [...factoid.says, line("f1", `${FACTOIDS}usesAttestation`, `${ENTITY}att`), line("att", TYPE, `${FACTOIDS}Attestation`)] };
  const container = document.createElement("div");
  const root = createRoot(container);
  const outsideFold = () => {
    const copy = container.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("details").forEach((fold) => { fold.remove(); });
    return copy.textContent;
  };
  try {
    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(named, profile), note: named.note ?? "", modelCommit: COMMIT, cards: TERMS, number: null, shape: null })); await Promise.resolve(); });
    expect(container.querySelector("details")?.open).toBe(false);
    expect(container.querySelector("summary")?.textContent).toBe("Evidence");
    expect(outsideFold()).toContain("Ortwin Fabelmann");
    expect(outsideFold()).not.toContain("Attested once in the head.");
    expect(container.querySelector("details")?.textContent).toContain("Attested once in the head.");

    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(claimed, profile), note: claimed.note ?? "", modelCommit: COMMIT, cards: TERMS, number: null, shape: null })); await Promise.resolve(); });
    expect(outsideFold()).not.toContain("The petition is granted.");
    expect(container.querySelector("details")?.textContent).toContain("The petition is granted.");
    expect(outsideFold()).not.toContain("usesAttestation");
    expect(container.querySelector("details")?.textContent).toContain("usesAttestation");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("reads a statement as Daniel's card when the profile shapes one: number, kind, who in which role, then the rest", async () => {
  // Spec: Johannes, 4 Nov 09:44, the regest viewer "exactly like daniel intended it"; the bar is Daniel's
  // `regest_viewer.py` render_statement (orchestrator, 09:53): "#n", a kind badge from the class of the event or
  // state the statement asserts, its participants as "actor as role", then its other properties. Which properties
  // assert the content and read a participation is the project's profile (AB-5), never a constant in the web.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const shape = { content: new Set([`${FACTOIDS}asserts`]), participation: { property: `${REGISTER}hasParticipation`, actor: `${REGISTER}participant`, role: `${REGISTER}hasRole` } };
  const withActor: FixtureStatement = { ...factoid, says: [...factoid.says, line("p1", `${REGISTER}participant`, `${ENTITY}ortwin`)] };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(withActor, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: 4, shape })); await Promise.resolve(); });
    const head = container.querySelector("p");
    expect(head?.textContent).toContain("#4");
    expect(head?.textContent).toContain("Petition");
    expect(head?.textContent).not.toContain("Factoid");
    // Contract of 25 Nov (Daniel's card): who takes part, one line each, under the data model's own label ("Hat
    // Beteiligung"), each by name alone; the participant's kind is its entity card's (it replaces usability round 5).
    const labels = () => [...container.querySelectorAll("dt")].map((term) => term.textContent);
    expect(labels()).toContain("has participation");
    const participants = [...container.querySelectorAll("dd")].find((detail) => detail.textContent.includes(" as "));
    expect(participants?.textContent).toBe("Ortwin Fabelmann as Petitioner");
    expect(container.textContent).not.toContain("Participation");
    expect(labels()).toContain("has date");

    await act(async () => { root.render(createElement(DetailLevelContext.Provider, { value: "technical" }, createElement(StatementSummary, { layout: laidOut(withActor, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: 4, shape }))); await Promise.resolve(); });
    const named = [...container.querySelectorAll("dt")].find((term) => term.textContent === "has participation")?.nextElementSibling;
    expect(named?.textContent).toBe("Ortwin Fabelmann as Petitioner");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("names a claim's participant by the person its mention stands for, the mention's words beside at the technical level, its status at the head", async () => {
  // Spec: the brief (9 Dec): where the data model has a claim name a mention, the card shows the person, not the
  // mention record; Daniel's viewer on main: the mention's words beside the name at the technical level, a status mark
  // at the head.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const shape = {
    content: new Set([`${FACTOIDS}asserts`]),
    participation: { property: `${REGISTER}hasParticipation`, actor: `${REGISTER}participant`, role: `${REGISTER}hasRole` },
    status: { property: `${FACTOIDS}hasStatus`, unmarked: new Set<string>() },
  };
  const claim: FixtureStatement = { ...factoid, says: [...factoid.says, line("p1", `${REGISTER}participant`, `${ENTITY}m1`), line("f1", `${FACTOIDS}hasStatus`, `${FACTOIDS}contested`)] };
  const mention: FixtureStatement = { number: 2, words: [{ start: 10, end: 18, quote: "Ortwinus" }], says: [line("m1", TYPE, `${FACTOIDS}Mention`), line("m1", `${FACTOIDS}refersTo`, `${ENTITY}att`), line("att", `${FACTOIDS}attests`, `${ENTITY}ortwin`)] };
  const contested = card(`${FACTOIDS}contested`, "individual", "umstritten", "contested");
  const body = servedRegest([{ source: "t1#4", statements: [claim, mention] }], { terms: Object.fromEntries([...CARDS, contested].map((each) => [each.iri, {}])) });
  const statements = body.results[0]?.statements ?? [];
  const entityOf = mentionEntities(statements, [`${FACTOIDS}refersTo`, `${FACTOIDS}attests`]);
  const served = statements.find((each) => each.number === 1);
  if (served === undefined) throw new Error("not served");
  const layout = layOutStatement(describeStatement(served, individualsByView(body).get(null) ?? new Map(), entityOf), NO_VIEW_PROFILE, () => []);
  const terms = new Map([...TERMS, [contested.iri, contested]]);
  const container = document.createElement("div");
  const root = createRoot(container);
  const show = (level: DetailLevel) => createElement(DetailLevelContext.Provider, { value: level }, createElement(StatementSummary, { layout, note: "", modelCommit: COMMIT, cards: terms, number: 1, shape }));
  const participants = () => [...container.querySelectorAll("dt")].find((term) => term.textContent === "has participation")?.nextElementSibling?.textContent;
  try {
    await act(async () => { root.render(show("details")); await Promise.resolve(); });
    expect(participants()).toBe("Ortwin Fabelmann as Petitioner");
    expect(container.querySelector("p")?.textContent).toContain("contested");
    expect([...container.querySelectorAll("dt")].map((term) => term.textContent)).not.toContain("hasStatus");
    await act(async () => { root.render(show("technical")); await Promise.resolve(); });
    expect(participants()).toBe("Ortwin Fabelmann Ortwinus as Petitioner");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("keeps a participation that says more than who and in which role as written, dropping nothing", async () => {
  // Spec: Sol review R6 (4 Nov): the card reads a participation as "actor as role" only when that is all it says; a
  // participation with a further property, or an actor described further, stays a row as written (F94: drop none).
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const shape = { content: new Set([`${FACTOIDS}asserts`]), participation: { property: `${REGISTER}hasParticipation`, actor: `${REGISTER}participant`, role: `${REGISTER}hasRole` } };
  const detailed: FixtureStatement = { ...factoid, says: [...factoid.says, line("p1", `${REGISTER}participant`, `${ENTITY}ortwin`), line("p1", `${REGISTER}unlistedNote`, text("per procuratorem"))] };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(detailed, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: 1, shape })); await Promise.resolve(); });
    expect(container.textContent).toContain("per procuratorem");
    expect(container.textContent).toContain("Ortwin Fabelmann");
    expect(container.textContent).toContain("Petitioner");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("reads a date as one date and an amount as one amount by the profile, keeping what the reading doesn't use", async () => {
  // Spec: usability round 3 (4 Nov), P2: a date took 7 raw rows ("day ---26", "month --08", …) and an amount a nested
  // box; "Show 26 Aug 1455 (Julian) … and 8 marks of silver, with the structure on request". Which classes and
  // properties read so is the profile's (AB-5), never a constant in the web.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const readings = {
    dates: { classes: [`${FACTOIDS}DateRecord`], year: `${REGISTER}year`, month: `${REGISTER}month`, day: `${REGISTER}day`, calendar: `${FACTOIDS}hasCalendar`, expression: null },
    amounts: { classes: [`${REGISTER}Amount`], value: `${REGISTER}value`, unit: `${REGISTER}unit` },
  };
  const dated: FixtureStatement = {
    ...factoid,
    says: [
      ...factoid.says.filter((said) => !said[1].endsWith("inXSDDate")),
      line("d1", `${REGISTER}year`, text("1452")), line("d1", `${REGISTER}month`, text("--03")), line("d1", `${REGISTER}day`, text("---01")),
      line("petition", `${REGISTER}fee`, `${ENTITY}fee1`), line("fee1", TYPE, `${REGISTER}Amount`), line("fee1", `${REGISTER}value`, text("8")), line("fee1", `${REGISTER}unit`, text("marks of silver")),
    ],
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(dated, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: null, shape: null, readings })); await Promise.resolve(); });
    expect(container.textContent).toContain("1 Mar 1452 (Julian calendar)");
    expect(container.textContent).toContain("8 marks of silver");
    expect([...container.querySelectorAll("dt")].map((term) => term.textContent)).not.toContain("date (XSD)");
    expect(container.textContent).not.toContain("---01");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
  // reads a statement that is itself a date as one date, under its number and kind.
  {
    // Spec: round 4's render (4 Nov): a date record stated on its own line still showed its seven raw rows ("day ---29",
    // "month --04", …); it reads as one date, as the dates inside statements do (usability round 3, P2).
    Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
    await i18n.changeLanguage("en");
    const readings = { dates: { classes: [`${FACTOIDS}DateRecord`], year: `${REGISTER}year`, month: `${REGISTER}month`, day: `${REGISTER}day`, calendar: null, expression: null }, amounts: null };
    const dateOnly: FixtureStatement = { ...factoid, says: [line("d9", TYPE, `${FACTOIDS}DateRecord`), line("d9", `${REGISTER}year`, text("1458")), line("d9", `${REGISTER}month`, text("--04")), line("d9", `${REGISTER}day`, text("---29"))] };
    const container = document.createElement("div");
    const root = createRoot(container);
    try {
      await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(dateOnly, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: 7, shape: null, readings })); await Promise.resolve(); });
      expect(container.querySelector("p")?.textContent).toContain("#7");
      expect(container.textContent).toContain("29 Apr 1458");
      expect(container.textContent).not.toContain("---29");
    } finally {
      await act(async () => { root.unmount(); await Promise.resolve(); });
    }
  }
});

it("shows the essentials, the details or the technical view, as Daniel's three levels do", async () => {
  // Spec: Daniel's viewer, the bar (4 Nov): "Three levels of detail, switched globally": the essentials (what each
  // statement says), details (notes and the evidence), technical (the structure). Details is today's view.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const profile: AboxViewProfile = { ...NO_VIEW_PROFILE, evidenceClasses: new Set([`${FACTOIDS}Attestation`]) };
  const claimed: FixtureStatement = { ...factoid, note: "The petition is granted.", says: [...factoid.says, line("f1", `${FACTOIDS}usesAttestation`, `${ENTITY}att`), line("att", TYPE, `${FACTOIDS}Attestation`)] };
  const container = document.createElement("div");
  const root = createRoot(container);
  const show = async (level: DetailLevel) => {
    await act(async () => {
      root.render(createElement(DetailLevelContext.Provider, { value: level }, createElement(StatementSummary, { layout: laidOut(claimed, profile), note: claimed.note ?? "", modelCommit: COMMIT, cards: TERMS, number: 1, shape: null })));
      await Promise.resolve();
    });
  };
  try {
    await show("essentials");
    expect(container.textContent).toContain("Petition");
    expect(container.textContent).not.toContain("The petition is granted.");
    expect(container.querySelector("details")).toBeNull();
    await show("details");
    expect(container.textContent).toContain("The petition is granted.");
    expect(container.querySelector("details")?.open).toBe(false);
    await show("technical");
    expect(container.querySelector("details")?.open).toBe(true);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
  // shows a date's raw rows under its reading at the technical level.
  {
    // Spec: Sol review R10 (4 Nov) and the design note: Technical shows the structure, here a date's own rows, under the
    // one-line reading the other levels show (Daniel's level 3: raw dates).
    Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
    await i18n.changeLanguage("en");
    const readings = { dates: { classes: [`${FACTOIDS}DateRecord`], year: `${REGISTER}year`, month: `${REGISTER}month`, day: `${REGISTER}day`, calendar: null, expression: null }, amounts: null };
    const dated: FixtureStatement = { ...factoid, says: [...factoid.says.filter((said) => !said[1].endsWith("inXSDDate")), line("d1", `${REGISTER}year`, text("1452")), line("d1", `${REGISTER}month`, text("--03")), line("d1", `${REGISTER}day`, text("---01"))] };
    const container = document.createElement("div");
    const root = createRoot(container);
    const show = async (level: DetailLevel) => {
      await act(async () => {
        root.render(createElement(DetailLevelContext.Provider, { value: level }, createElement(StatementSummary, { layout: laidOut(dated, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: null, shape: null, readings })));
        await Promise.resolve();
      });
    };
    try {
      await show("details");
      expect(container.textContent).toContain("1 Mar 1452");
      expect(container.textContent).not.toContain("---01");
      await show("technical");
      expect(container.textContent).toContain("1 Mar 1452");
      expect(container.textContent).toContain("---01");
    } finally {
      await act(async () => { root.unmount(); await Promise.resolve(); });
    }
  }
});

it("names a role the data describes by its class, not with 'as', so a person isn't read as a church", async () => {
  // Spec: Daniel's viewer (participant): "A benefice is a role, but 'X as <benefice>' misreads as X being the church:
  // name the class." A role from the data model (petitioner) still reads "as petitioner".
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const shape = { content: new Set([`${FACTOIDS}asserts`]), participation: { property: `${REGISTER}hasParticipation`, actor: `${REGISTER}participant`, role: `${REGISTER}hasRole` } };
  const provided: FixtureStatement = {
    ...factoid,
    says: [
      ...factoid.says.filter((said) => said[1] !== `${REGISTER}hasRole`),
      line("p1", `${REGISTER}participant`, `${ENTITY}ortwin`), line("p1", `${REGISTER}hasRole`, `${ENTITY}chapel`),
      line("chapel", TYPE, `${REGISTER}Benefice`), line("chapel", LABEL, text("chapel of St Mary")),
    ],
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(provided, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: 1, shape })); await Promise.resolve(); });
    // The line is found by its participant; the benefice stands on a line of its own under the person (S3).
    const participants = [...container.querySelectorAll("dd")].find((detail) => detail.textContent.includes("Ortwin Fabelmann"));
    expect(participants?.textContent).toContain("Ortwin Fabelmann");
    expect(participants?.textContent).toContain("Ortwin FabelmannBenefice: chapel of St Mary");
    expect(participants?.textContent).not.toContain(" as ");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("words a role the data gives as an individual by the profile's role words, in the reader's language", async () => {
  // Spec: Johannes, 4 Nov 16:37-16:39 (orchestrator 17:00): "as previous holder of …"; the words come from the project's
  // profile (interim, until its data model labels role terms), by the event's class and the role's class, never the web.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const roleWords = [{ event: `${REGISTER}Petition`, roleClass: `${REGISTER}Benefice`, words: [{ language: "en", text: "petitioner for" }, { language: "de", text: "Bittsteller um" }] }];
  const shape = { content: new Set([`${FACTOIDS}asserts`]), participation: { property: `${REGISTER}hasParticipation`, actor: `${REGISTER}participant`, role: `${REGISTER}hasRole`, roleWords } };
  const provided: FixtureStatement = {
    ...factoid,
    says: [
      ...factoid.says.filter((said) => said[1] !== `${REGISTER}hasRole`),
      line("p1", `${REGISTER}participant`, `${ENTITY}ortwin`), line("p1", `${REGISTER}hasRole`, `${ENTITY}chapel`),
      line("chapel", TYPE, `${REGISTER}Benefice`), line("chapel", LABEL, text("chapel of St Mary")),
    ],
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  const participantLine = () => [...container.querySelectorAll("dd")].find((detail) => detail.textContent.includes("Ortwin Fabelmann"))?.textContent;
  try {
    await i18n.changeLanguage("en");
    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(provided, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: 1, shape })); await Promise.resolve(); });
    expect(participantLine()).toBe("Ortwin Fabelmann as petitioner for chapel of St Mary");
    await i18n.changeLanguage("de");
    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(provided, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: 1, shape })); await Promise.resolve(); });
    expect(participantLine()).toBe("Ortwin Fabelmann als Bittsteller um chapel of St Mary");
  } finally {
    await i18n.changeLanguage("en");
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});

it("names a value that another shown statement is about as that statement, '#4 Vacancy', and chooses it", async () => {
  // Spec: usability round 5 (4 Nov), P2: "acknowledges" rows showed clipped source fragments plus "Vacancy" and didn't
  // name the statement they point to: "Name the target as '#4 Vacancy' and link it to that card".
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const shape = { content: new Set([`${FACTOIDS}asserts`]), participation: { property: `${REGISTER}hasParticipation`, actor: `${REGISTER}participant`, role: `${REGISTER}hasRole` } };
  const acknowledging: FixtureStatement = {
    ...factoid,
    says: [
      ...factoid.says,
      line("petition", `${REGISTER}acknowledges`, `${ENTITY}vacancy`),
      line("vacancy", TYPE, `${REGISTER}Vacancy`), line("vacancy", LABEL, text("vac. p. o. Johannis")),
    ],
  };
  const chosen = vi.fn();
  const references = { labelOf: new Map([[`${ENTITY}vacancy`, "#4 Vacancy"]]), onChoose: chosen };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(acknowledging, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: 3, shape })); await Promise.resolve(); });
    expect(container.textContent).toContain("vac. p. o. Johannis");

    await act(async () => { root.render(createElement(StatementSummary, { layout: laidOut(acknowledging, NO_VIEW_PROFILE), note: "", modelCommit: COMMIT, cards: TERMS, number: 3, shape, references })); await Promise.resolve(); });
    const reference = [...container.querySelectorAll("button")].find((button) => button.textContent === "#4 Vacancy");
    expect(reference).toBeDefined();
    expect(container.textContent).not.toContain("vac. p. o. Johannis");
    await act(async () => { reference?.click(); await Promise.resolve(); });
    expect(chosen).toHaveBeenCalledWith(`${ENTITY}vacancy`);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});
