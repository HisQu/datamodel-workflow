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

  it("makes a file name from the title", () => {
    expect(proposalFileName("Fictional: monastic houses!", "md")).toBe("fictional-monastic-houses.md");
    expect(proposalFileName("???", "ttl")).toBe("change-set.ttl");
  });
});
