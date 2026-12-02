import { describe, expect, it } from "vitest";
import { fictionalReview } from "../state/reviewFixtures";
import { proposalFileName, proposalMarkdown } from "./proposalMarkdown";

describe("proposalMarkdown", () => {
  it("holds the title, origin, explanation, changes and decisions", () => {
    const review = fictionalReview({
      changeSet: {
        ...fictionalReview().changeSet,
        originThreadEntries: ["thread#3"],
        history: [{ event: "send_back", actor: "u", at: "2026-10-20", reason: "Split the abbey." }],
      },
    });
    const text = proposalMarkdown(review, [], null, (userId) => `Name of ${userId}`);
    expect(text).toContain("# Rename monks");
    expect(text).toContain("- Saved from Thread entry thread#3");
    expect(text).toContain("send_back · Name of u: Split the abbey.");
    expect(text).toContain("- ontology_module “Fictional core”: modified");
  });

  // Spec: the Sol review of 2 Dec (S5): a widened domain changes no term, so it stays with its module; the download
  // still holds it, under the module's name.
  it("holds what a module changes about no term, under the module's name", () => {
    const review = fictionalReview();
    const [module] = review.items;
    const line = '<https://example.org/fictional#holds> <http://www.w3.org/2000/01/rdf-schema#domain> _:union .';
    const unit = { key: `item:${module?.itemId ?? ""}`, kind: "item", digest: "d", items: [], change: "changed", term: null, termKind: null, addedTriples: [line], removedTriples: [], addedCount: 1, removedCount: 0, bulkRefusal: null } as const;

    const text = proposalMarkdown(review, [unit], null, (userId) => userId);

    expect(text).toContain(`### Fictional core (changed)`);
    expect(text).toContain(line);
  });

  it("makes a file name from the title", () => {
    expect(proposalFileName("Fictional: monastic houses!", "md")).toBe("fictional-monastic-houses.md");
    expect(proposalFileName("???", "ttl")).toBe("change-set.ttl");
  });
});
