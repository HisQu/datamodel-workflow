import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { NO_FINDINGS, type ShapeViolation, type ShapeViolations } from "../../../api/content/mergeBlockDecoders";
import { CheckSummary } from "./DefinitionPanel";
import type { DefinitionCheck } from "./useDefinitionCheck";

// Spec: reviews.md R-3, B6. The editor says what the merge would say: "would accept" is never
// claimed past the review's shapes, and a violation the draft brings is named before saving.
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: { count?: number }) => (values?.count === undefined ? key : `${key}:${values.count}`),
  }),
}));

const violation = (message: string): ShapeViolation => ({
  checkId: "01a158ff-b22c-7065-9593-fedc1bdcf4b9@fictional",
  checkTitle: "DMW process shapes",
  finding: { message, severity: "violation", focus: null, rule: "sh:MinCountConstraintComponent" },
});

const shapes = (introduced: readonly ShapeViolation[], preExisting: readonly ShapeViolation[]): ShapeViolations => ({
  introduced,
  preExisting,
  upstream: [],
  unlistedIntroduced: 0,
  uncomparedCheckIds: [],
  nonBlocking: NO_FINDINGS,
});

const shown = (check: DefinitionCheck) => renderToStaticMarkup(createElement(CheckSummary, { check }));

describe("CheckSummary", () => {
  it("names the violation a draft brings, and counts those main already had", () => {
    const html = shown({
      status: "checked",
      problems: [],
      plans: null,
      declaredInputs: null,
      inputFills: null,
      shapes: {
        status: "checked",
        shapes: shapes(
          [violation("PS-1: every process item version has a description of at most 200 characters.")],
          [violation("PS-1: old")],
        ),
      },
    });

    expect(html).toContain("authoring.check.blocked:1");
    expect(html).toContain("DMW process shapes: </span>PS-1: every process item version has a description");
    expect(html).toContain("authoring.check.preExisting:1");
    expect(html).not.toContain("authoring.check.passes");
  });

  it("says the shapes find nothing new only after they ran", () => {
    const pending = shown({
      status: "checked",
      problems: [],
      plans: null,
      declaredInputs: null,
      inputFills: null,
      shapes: { status: "checking" },
    });
    const clean = shown({
      status: "checked",
      problems: [],
      plans: null,
      declaredInputs: null,
      inputFills: null,
      shapes: { status: "checked", shapes: shapes([], []) },
    });

    expect(pending).toContain("authoring.check.shapesChecking");
    expect(pending).not.toContain("authoring.check.passes");
    expect(clean).toContain("authoring.check.passesShapes");
  });

  it("claims nothing about checks it could not compare (Sol R2 S4)", () => {
    const html = shown({
      status: "checked",
      problems: [],
      plans: null,
      declaredInputs: null,
      inputFills: null,
      shapes: {
        status: "checked",
        shapes: { ...NO_FINDINGS, uncomparedCheckIds: ["shapes@big"], nonBlocking: NO_FINDINGS },
      },
    });

    expect(html).not.toContain("authoring.check.passesShapes");
    expect(html).toContain("authoring.check.passes");
    expect(html).toContain("authoring.check.uncompared:1");
  });
});
