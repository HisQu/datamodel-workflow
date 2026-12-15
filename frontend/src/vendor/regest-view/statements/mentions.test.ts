import { describe, expect, it } from "vitest";
import { individualsByView, type ServedStatement } from "../servedView";
import { LABEL, servedRegest, text, TYPE, type FixtureStatement, type Said } from "../testing/servedRegest";
import { regestParts } from "../view/regestParts";
import { documentEntities } from "../view/entities/regestEntities";
import { statementCard, statementStatus } from "./statementCard";
import { absorbNamedIndividuals, describeStatement, layOutStatement, mentionEntities, nestSaid, NO_VIEW_PROFILE, viewProfileOf } from "./statementModel";
import "regest-view-host";

// A fictional factoid model whose claims name the mentions they hang on (mention → attestation → entity), and a status
// the data model lists as terms. No real person, place, source or term.
const MODEL = "http://fictional.example.invalid/factoids#";
const ENTITY = "http://dmw.example.invalid/id/extractions/t1/4/entities/";
const m = (name: string) => `${MODEL}${name}`;
const e = (name: string) => `${ENTITY}${name}`;
const line = (subject: string, predicate: string, object: Said[2]): Said => [e(subject), m(predicate), typeof object === "string" && !object.startsWith("http") ? e(object) : object];
const typed = (subject: string, kind: string): Said => [e(subject), TYPE, m(kind)];
const named = (subject: string, name: string): Said => [e(subject), LABEL, text(name)];
const at = (number: number, says: Said[], start: number, quote: string): FixtureStatement => ({ number, says, words: [{ start, end: start + quote.length, quote }] });

const PROFILE = viewProfileOf({ schema: "dmw-abox-view/1", content: {
  evidence: { classes: [m("Mention"), m("Attestation")], properties: [m("hasStatus")] },
  mentions: [m("Mention")],
  mention_path: [m("refersTo"), m("attests")],
  mention_successor: m("supersededBy"),
  entity_links: [m("attests")],
  word_links: [m("attests")],
  entities: [{ classes: [m("Person")] }, { classes: [m("Benefice")] }],
  statements: {
    content: [m("asserts")],
    participation: { property: m("participation"), actor: m("actor"), role: m("inRole") },
    status: { property: m("hasStatus"), unmarked: [m("candidate")] },
  },
} }) ?? NO_VIEW_PROFILE;
const PARENTS: Record<string, string[]> = { [m("ExplicitMention")]: [m("Mention")] };
const parentsOf = (iri: string) => PARENTS[iri] ?? [];

const TEXT = "Ortwinus vic. Sonstwo prov. Ortwinus de vic.";
// Each entity in a statement of its own with its attestation; its mentions in the text, each in another.
const STATEMENTS = [
  at(1, [typed("ortwin", "Person"), named("ortwin", "Ortwin Fabelmann"), typed("att1", "Attestation"), line("att1", "attests", "ortwin")], 0, "Ortwinus"),
  at(2, [typed("vic", "Benefice"), named("vic", "Vikarie zu Sonstwo"), typed("att2", "Attestation"), line("att2", "attests", "vic")], 9, "vic. Sonstwo"),
  at(3, [typed("m1", "ExplicitMention"), line("m1", "refersTo", "att1")], 28, "Ortwinus"),
  at(4, [typed("m2", "ExplicitMention"), line("m2", "refersTo", "att2")], 40, "vic."),
  // The claim in the newer pattern: its participant and its benefice as role are the mentions it hangs on.
  at(5, [
    typed("f5", "Factoid"), line("f5", "asserts", "prov5"), line("f5", "hasStatus", m("contested")),
    typed("prov5", "Provision"), line("prov5", "participation", "p5"), line("p5", "actor", "m1"), line("p5", "inRole", "m2"),
  ], 22, "prov."),
  // The same claim as data of an older version writes it: the participant and the role are the entities.
  at(6, [
    typed("f6", "Factoid"), line("f6", "asserts", "prov6"), line("f6", "hasStatus", m("candidate")),
    typed("prov6", "Provision"), line("prov6", "participation", "p6"), line("p6", "actor", "ortwin"), line("p6", "inRole", "vic"),
  ], 22, "prov."),
  // One person taking part three times, once through a mention, once with no role: one participant, each role once.
  at(7, [
    typed("f7", "Factoid"), line("f7", "asserts", "prov7"),
    typed("prov7", "Provision"), line("prov7", "participation", "p7a"), line("p7a", "actor", "ortwin"), line("p7a", "inRole", "vic"),
    line("prov7", "participation", "p7b"), line("p7b", "actor", "m1"), line("p7b", "inRole", "m2"),
    line("prov7", "participation", "p7c"), line("p7c", "actor", "ortwin"),
  ], 22, "prov."),
];
const body = servedRegest([{ source: "t1#4", statements: STATEMENTS }], { terms: { [m("contested")]: {}, [m("candidate")]: {} } });
const statements = body.results[0]?.statements ?? [];
const individuals = individualsByView(body).get(null) ?? new Map();
const entityOf = mentionEntities(statements, PROFILE.mentionPath ?? []);
const served = (number: number) => statements.find((each) => each.number === number) as ServedStatement;
const laidOut = (number: number) => layOutStatement(describeStatement(served(number), individuals, entityOf), PROFILE, parentsOf);
const cardOf = (number: number) => statementCard(nestSaid(laidOut(number).said)[0], PROFILE.statements);
const nameOf = (value: unknown) => (value !== null && typeof value === "object" && "individual" in value ? (value as { individual: { name: string | null } }).individual.name : null);

describe("a claim names the mention it hangs on, and the view reads the entity through it", () => {
  it("shows a claim's participant and its benefice as role as the person and the benefice, not their mentions", () => {
    // Spec: the brief (9 Dec): "a claim's participant shows as the person/place, not the mention"; Daniel's viewer on
    // main (`entity_of`): mention → attestation → proxy, the path the project's view names (`mention_path`).
    const card = cardOf(5);
    expect(card?.participants.map(({ actor, roles }) => [nameOf(actor), ...roles.map(nameOf)])).toEqual([["Ortwin Fabelmann", "Vikarie zu Sonstwo"]]);
    // The mention stays known beside its entity, for the technical level (Daniel's: its words beside the name).
    const actor = card?.participants[0]?.actor;
    expect(actor?.kind === "individual" ? actor.mention?.iri : null).toBe(e("m1"));
  });

  it("reads data of an older version, whose claims name the entity itself, as before", () => {
    // Spec: the brief: "old-pattern data still renders (stored runs keep their version, nothing is migrated)".
    const card = cardOf(6);
    expect(card?.participants.map(({ actor, roles }) => [nameOf(actor), ...roles.map(nameOf)])).toEqual([["Ortwin Fabelmann", "Vikarie zu Sonstwo"]]);
    expect(card?.participants[0]?.actor).not.toHaveProperty("mention");
  });

  it("lists a person who takes part several times once, with each role once", () => {
    // Spec: the reading-round contract of 15 Dec, after a card listed one person three times (#31): the same
    // participant is listed once per card.
    expect(cardOf(7)?.participants.map(({ actor, roles }) => [nameOf(actor), ...roles.map(nameOf)])).toEqual([["Ortwin Fabelmann", "Vikarie zu Sonstwo"]]);
  });

  it("reads a mention whose path ends at two entities as the mention, never guessing one", () => {
    // Spec: #256's rule, as the entity cards follow it: where the data does not say whose a record is, none takes it.
    const twice = servedRegest([{ source: "t1#4", statements: [at(1, [line("m9", "refersTo", "att9"), line("att9", "attests", "ortwin"), line("att9", "attests", "vic")], 0, "Ortwinus")] }]);
    expect(mentionEntities(twice.results[0]?.statements ?? [], PROFILE.mentionPath ?? []).has(e("m9"))).toBe(false);
    // Nor one that refers to two attestations, even if only one of them names an entity.
    const split = servedRegest([{ source: "t1#4", statements: [at(1, [line("m9", "refersTo", "att8"), line("m9", "refersTo", "att9"), line("att9", "attests", "ortwin")], 0, "Ortwinus")] }]);
    expect(mentionEntities(split.results[0]?.statements ?? [], PROFILE.mentionPath ?? []).has(e("m9"))).toBe(false);
    expect(entityOf.get(e("m1"))).toBe(e("ortwin"));
  });

  it("reads a mention given to another entity at its last successor", () => {
    // Spec: Daniel's viewer on main (`current`, `entity_of`; its test of a superseded mention): a claim keeps the mention
    // it hangs on, and a correction that gives the words to another entity supersedes the mention, so the claim reads
    // the successor's entity; a cycle ends the walk.
    const corrected = servedRegest([{ source: "t1#4", statements: [at(1, [
      line("m7", "refersTo", "att1"), line("m7", "supersededBy", "m8"), line("m8", "refersTo", "att2"), line("m8", "supersededBy", "m7"),
      line("att1", "attests", "ortwin"), line("att2", "attests", "vic"),
    ], 0, "Ortwinus")] }]).results[0]?.statements ?? [];
    expect(mentionEntities(corrected, PROFILE.mentionPath ?? [], PROFILE.mentionSuccessor).get(e("m7"))).toBe(e("vic"));
    // A view that names no successor reads each mention as written.
    expect(mentionEntities(corrected, PROFILE.mentionPath ?? []).get(e("m7"))).toBe(e("ortwin"));
  });

  it("lists a claim on the cards of the entities its mentions stand for, in either version", () => {
    // Spec: Daniel's `involved` follows the slot's mention to its entity; the person's card lists the claims about them.
    const placement = regestParts([{ segmentPath: "entry", segmentType: "entry", text: TEXT, start: 0, end: TEXT.length }], body.results.map((result) => ({ ...result, accepted: true })));
    const placed = [...placement.parts.values(), placement.unplaced].flat();
    const lines = absorbNamedIndividuals(placed, (item) => layOutStatement(describeStatement(item.statement, individuals, entityOf), PROFILE, parentsOf));
    const cards = documentEntities({ lines, individuals: [...individuals.values()], placement, profile: PROFILE, parentsOf, entityOf }).flatMap((group) => group.cards);
    expect(cards.map((card) => [card.name, card.statements])).toEqual([
      ["Ortwin Fabelmann", ["t1#4#5", "t1#4#6", "t1#4#7"]],
      ["Vikarie zu Sonstwo", ["t1#4#5", "t1#4#6", "t1#4#7"]],
    ]);
  });
});

describe("a statement's review status heads its card where the data gives one", () => {
  it("shows the status the data gives once, at the card's head, and none the view leaves unmarked", () => {
    // Spec: the brief: "can show the derived status when present … show nothing otherwise"; Daniel's viewer marks a
    // status but the candidate ("umstritten" for contested, `status`).
    const contested = statementStatus(laidOut(5), PROFILE.statements);
    expect(contested.status).toBe(m("contested"));
    expect(contested.layout.evidence.flatMap((description) => description.rows).map((row) => row.property)).not.toContain(m("hasStatus"));
    expect(statementStatus(laidOut(6), PROFILE.statements).status).toBeNull();
    // Without a status in the data, as before a derived graph is served, the card shows none and keeps every row.
    const unstated = layOutStatement(describeStatement({ ...served(5), rows: served(5).rows.filter((row) => row.predicate !== m("hasStatus")) }, individuals, entityOf), PROFILE, parentsOf);
    expect(statementStatus(unstated, PROFILE.statements)).toEqual({ status: null, layout: unstated });
    // A statement that reads as no card (its content is described elsewhere) keeps its status among its rows.
    const bare = layOutStatement(describeStatement({ ...served(5), subjects: [e("f5")], rows: served(5).rows.filter((row) => row.subject === e("f5")) }, individuals, entityOf), PROFILE, parentsOf);
    expect(statementStatus(bare, PROFILE.statements)).toEqual({ status: null, layout: bare });
  });
});
