import { describe, expect, it } from "vitest";
import type { TermCard } from "../../../api/content/ontologyApi";
import type { TermCards } from "../../ontology";
import { EX, fictionalReview } from "../state/reviewFixtures";
import { reviewTermNames } from "./conflictTermNames";

function card(name: string, labels: TermCard["labels"]): TermCard {
  return {
    iri: `${EX}${name}`,
    kind: "individual",
    labels,
    definitions: [],
    parents: [],
    domain: [],
    range: [],
    module: "core@a",
    deprecated: false,
    replacedBy: [],
  };
}

// Spec: usability round 4 (P1, P-F) and the orchestrator's answer of 4 Nov: a project's terms can carry their labels
// in the project's pinned core modules, not in the change set; the review asks the data model's term cards at the
// change set's model version before any fallback. The conflict check's own labels stay first (R3-1).
describe("the review's term names", () => {
  const check = fictionalReview().conflictCheck;
  const cards: TermCards = new Map([
    [
      `${EX}trigger_bearer`,
      card("trigger_bearer", [
        { text: "Auslöser Inhaber", language: "de" },
        { text: "Holder trigger", language: "en" },
      ]),
    ],
    [`${EX}Monk`, card("Monk", [{ text: "Monk (card)", language: "en" }])],
  ]);
  const checked =
    check === null ? null : { ...check, termLabels: { [`${EX}Monk`]: [{ text: "Monk", language: "en" }] } };

  it("names a term the change set doesn't label by its label in the data model, in the reader's language", () => {
    expect(reviewTermNames(checked, cards, "de")[`${EX}trigger_bearer`]).toBe("Auslöser Inhaber");
    expect(reviewTermNames(checked, cards, "en")[`${EX}trigger_bearer`]).toBe("Holder trigger");
    // keeps the conflict check's label first.
    expect(reviewTermNames(checked, cards, "en")[`${EX}Monk`]).toBe("Monk");
    // names nothing it has no label for.
    expect(reviewTermNames(checked, null, "en")[`${EX}trigger_bearer`]).toBeUndefined();
  });
});
