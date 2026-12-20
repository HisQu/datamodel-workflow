import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import { readReleaseChecks } from "../../../api/knowledgeData/releaseCheckDecoders";
import i18n from "../../../i18n";
import ReleaseChecksPanel from "./ReleaseChecksPanel";

/** The Sol review's case (round 3), fictional: 400 violations, 100 listed by the engine. */
const CAPPED = {
  content_version: "01a00000-0000-7000-8000-000000000001@" + "b".repeat(40),
  status: "fail",
  members: [
    {
      extraction: "01a00000-0000-7000-8000-000000000002#7",
      written_against: null,
      status: "fail",
      terms: "pass",
      shapes: "fail",
      problems: [{ statement: null, reason: "Shapes violation: A person needs a name." }],
    },
    {
      extraction: "01a00000-0000-7000-8000-000000000002#17",
      written_against: null,
      status: "not_determined",
      terms: "pass",
      shapes: "not_determined",
      problems: [],
    },
  ],
  shapes: {
    engine: "fictional engine",
    asserted_triple_count: 800,
    inferred_triple_count: null,
    results: [
      {
        check_id: "01a00000-0000-7000-8000-000000000003@" + "c".repeat(40),
        kind: "shapes",
        status: "fail",
        summary: "400 violations of the shapes.",
        finding_count: 400,
        findings: Array.from({ length: 100 }, () => ({ message: "A person needs a name." })),
      },
    ],
  },
  consistency: { engine: "fictional engine", asserted_triple_count: 800, inferred_triple_count: 900, results: [] },
  attribution_complete: false,
  shortened: false,
};

const rendered = () =>
  renderToStaticMarkup(createElement(ReleaseChecksPanel, { checks: readReleaseChecks(CAPPED) }))
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ");

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("a release report whose findings the engine capped", () => {
  it("says how many findings are shown, listed and found, and that members are named from the listed ones", () => {
    const text = rendered();
    // Spec: 29 Oct QP-4 presenter fix: identical messages are grouped; listed/total counts remain exact.
    expect(text).toContain("1 shown · 100 listed · 400 in total");
    expect(text).toContain("members are named only from the listed ones");
    expect(text).not.toContain("This report keeps to its size limit");
  });

  it("shows a member no listed finding involves as not determined, with its terms result apart", () => {
    const text = rendered();
    expect(text).toContain("Terms: Pass · Shapes: Not determined");
    expect(text).toContain("Shapes outcome not determined");
    expect(text).toContain("Terms: Pass · Shapes: Fail");
  });
});
