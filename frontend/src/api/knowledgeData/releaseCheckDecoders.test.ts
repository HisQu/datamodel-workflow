import { describe, expect, it } from "vitest";
import { readReleaseChecks } from "./releaseCheckDecoders";

/** A refused release's report as the server sends it (`ReleaseChecks`, D4); fictional. */
const REFUSED = {
  content_version: "01a00000-0000-7000-8000-000000000001@" + "b".repeat(40),
  status: "fail",
  shapes: {
    engine: "fictional engine",
    asserted_triple_count: 12,
    inferred_triple_count: 20,
    results: [{ check_id: "01a00000-0000-7000-8000-000000000003@" + "c".repeat(40), kind: "shapes", status: "fail", summary: "1 violation.", findings: [{ message: "A person needs a name." }], finding_count: 1 }],
  },
  members: [
    {
      extraction: "01a00000-0000-7000-8000-000000000002#7",
      written_against: "01a00000-0000-7000-8000-000000000001@" + "a".repeat(40),
      status: "fail",
      terms: "pass",
      shapes: "fail",
      problems: [{ statement: null, reason: "Shapes violation at <urn:dmw:entity:ada>: A person needs a name." }],
    },
    { extraction: "01a00000-0000-7000-8000-000000000002#17", written_against: null, status: "no_instance_data", terms: null, shapes: null, problems: [] },
    { extraction: "01a00000-0000-7000-8000-000000000002#27", written_against: null, status: "not_determined", terms: "pass", shapes: "not_determined", problems: [] },
  ],
  consistency: {
    engine: "fictional engine",
    asserted_triple_count: 12,
    inferred_triple_count: 20,
    results: [
      {
        check_id: "consistency",
        kind: "consistency",
        status: "pass",
        summary: "No contradiction found by the OWL 2 RL subset (8 rules).",
        findings: [],
        finding_count: 0,
        rule_set: { name: "OWL 2 RL subset", rules: ["cax-dw", "eq-diff1"] },
      },
    ],
  },
  attribution_complete: false,
  shortened: true,
};

describe("a release's check report", () => {

  it("refuses a member status it does not know", () => {
    const member = { ...REFUSED.members[1], status: "upgraded" };
    expect(() => readReleaseChecks({ ...REFUSED, members: [member] })).toThrow();
  });
});
