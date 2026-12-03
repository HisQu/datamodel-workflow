// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { InstanceStatement } from "../../../../api/knowledgeData/knowledgeDataDecoders";
import { absorbNamedIndividuals, describeStatement, groupIndividuals, layOutStatement, NO_VIEW_PROFILE, viewProfileOf } from "../../../knowledgeData";
import { documentEntities } from "../../../../vendor/regest-view/view/entities/regestEntities";
import RegestSections from "../../../../vendor/regest-view/view/RegestSections";
import { regestParts } from "../../../../vendor/regest-view/view/regestParts";
import "./regestHost";

vi.mock("../../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children) }));

// A fictional entry: a person introduced with its attestation, named again by a coreferent mention that names only
// the attestation, in a claim and in a relation; a profile like the seeded one, with fictional terms. No real person.
const EX = "http://example.invalid/fictional#";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const DOCUMENT = "d1@aaa";
const iri = (name: string) => `<${EX}${name}>`;
const triple = (subject: string, predicate: string, object: string) => `${iri(subject)} ${predicate === TYPE ? `<${TYPE}>` : iri(predicate)} ${iri(object)} .`;
const statement = (number: number, triples: string[], start: number, quote: string): InstanceStatement => ({
  number, iri: "", note: "", triples, evidence: [{ segment: `${DOCUMENT}#head`, segmentIri: "", start, end: start + quote.length, quote }],
});
const STATEMENTS = [
  statement(1, [triple("mention1", TYPE, "Mention"), triple("mention1", "refersTo", "attestation1"), triple("attestation1", TYPE, "Attestation"),
    triple("attestation1", "attests", "ortwin"), triple("ortwin", TYPE, "Person")], 0, "Ortwin Fabelmann"),
  statement(2, [triple("mention2", TYPE, "Mention"), triple("mention2", "refersTo", "attestation1")], 30, "d."),
  statement(3, [triple("claim3", TYPE, "Claim"), triple("claim3", "asserts", "provision3"), triple("provision3", TYPE, "Provision"),
    triple("provision3", "actor", "ortwin")], 34, "prov."),
  statement(4, [triple("ortwin", "incardinatedIn", "sonstwo")], 17, "cler. Sonstwo"),
];
const PROFILE = viewProfileOf({ schema: "dmw-abox-view/1", content: {
  evidence: { classes: [`${EX}Mention`, `${EX}Attestation`] },
  entities: [{ classes: [`${EX}Person`], title: [{ language: "en", text: "Persons" }] }],
  entity_links: [`${EX}attests`],
} }) ?? NO_VIEW_PROFILE;

it("draws the profile's entity cards from the regest's lines: words reached through what stands for the entity, statements by their labels", async () => {
  // Spec: Daniel's render_entity (mentions through the attestation, coreferent ones included; statements by "#n Kind");
  // C-B7 AB-5: the groups and entity links are the project's profile; a line without a number, such as a relation,
  // named by what it says (IM-RULES: readable references, no internal keys).
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const individuals = groupIndividuals(STATEMENTS, "en");
  const placement = regestParts(DOCUMENT, [], [{ source: "r", model: "c@commit", accepted: true, statements: STATEMENTS }]);
  const placed = [...placement.parts.values(), placement.unplaced].flat();
  const lines = absorbNamedIndividuals(placed, (item) => layOutStatement(describeStatement(item.statement, individuals, () => false), PROFILE, () => []));
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(RegestSections, {
        lines, conclusions: [], labels: new Map([["r#3", "#1 Provision"]]), numbers: new Map([["r#3", 1]]),
        focus: { highlighted: new Set<string>(), selected: new Set<string>(), onPoint: vi.fn(), onSelect: vi.fn() },
        profile: PROFILE, cards: new Map([["commit", null]]), groups: documentEntities({ document: DOCUMENT, lines, individuals, placement, profile: PROFILE, parentsOf: () => [] }), extra: undefined, readings: undefined,
      }));
      await Promise.resolve();
    });
    const card = container.querySelector("#regest-entities li");
    // Its name, then its kind as its group gathers it (Daniel's `entity_kind` chip).
    expect(card?.querySelector("p .app-title")?.textContent).toBe("Ortwin Fabelmann");
    expect(card?.querySelector("p .app-mark-chip")?.textContent).toBe("Person");
    // Statements in reading order, as Daniel's card lists them: the relation's words come before the claim's.
    expect([...(card?.querySelectorAll("dd button") ?? [])].map((button) => button.textContent)).toEqual(["Ortwin Fabelmann", "d.", "incardinatedIn", "#1 Provision"]);
    expect(container.querySelector("#regest-conclusions")).toBeNull();
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});
