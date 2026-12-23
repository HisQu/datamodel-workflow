// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { decodeWorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { literalType } from "../../../api/content/processTerms";
import { OPEN_DOMAIN, type PlannedInput } from "../../../api/content/stepPlans";
import { served } from "../../../api/content/presentationFixtures";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import { processVocabulary } from "../../../api/generated/processVocabulary";
import i18n from "../../../i18n";
import ValueEditor from "../../threads/stepPlans/ValueEditor";
import { plannedCardFacts } from "./inputCardFacts";

/**
 * A project's subtype shown with its parent's view (ADR-0032 D8): the card says which view and
 * that only the subtype fits; a scalar subtype is entered in its base's field; and the editor
 * keeps what it does not edit. Module B chooses the view (`test_presentations.py`); these state
 * what the web app makes of its answer. Fictional types only.
 */

const P = processVocabulary.namespace;
const EX = "https://example.org/fictional/reports#";
const ref = (type: string): DataTypeRef => ({ type, many: false, segmentType: null, holds: [] });

// As module B serves them: an annual report shows with its base's Document view, a fiscal year
// is entered in its base's whole-number field.
const ANNUAL_REPORT = served(`${EX}AnnualReport`, { inspect: "thread_binding", target: `${P}Document`, via: "base" });
const FISCAL_YEAR = served(`${EX}FiscalYear`, { edit: "integer", target: literalType("integer"), via: "base" });

function planned(changes: Partial<PlannedInput>): PlannedInput {
  return {
    name: "report",
    label: "Report",
    description: "",
    accepts: [ref(`${EX}AnnualReport`)],
    required: true,
    source: "missing",
    value: null,
    default: null,
    wiredFrom: null,
    made: null,
    takesValue: false,
    takesItem: false,
    takesAnnotationSet: false,
    presentations: [ANNUAL_REPORT],
    itemKinds: [],
    asksPerson: false,
    asksEntry: false,
    domain: OPEN_DOMAIN,
    ...changes,
  };
}

let container: HTMLDivElement;
let root: Root;

beforeAll(async () => {
  await i18n.changeLanguage("en");
});
beforeEach(() => {
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
});

describe("parent-type views (ADR-0032 D8)", () => {
  it("shows an annual report with the Document view and says only an annual report fits", () => {
    const facts = plannedCardFacts(planned({}), null, i18n.t.bind(i18n));
    expect(facts.type).toBe("Annual report");
    expect(facts.shownAs).toBe("Shown as Document; only Annual report fits");
  });

  it("says nothing more where a core type has its own view", () => {
    const facts = plannedCardFacts(
      planned({
        accepts: [ref(`${P}Document`)],
        presentations: [served(`${P}Document`, { inspect: "thread_binding" })],
      }),
      null,
      i18n.t.bind(i18n),
    );
    expect(facts.shownAs).toBeNull();
  });

  it("enters a fiscal year, a subtype of xsd:integer, in a whole-number field", () => {
    act(() => {
      root.render(
        createElement(ValueEditor, {
          label: "Year",
          accepts: [ref(`${EX}FiscalYear`)],
          presentations: [FISCAL_YEAR],
          value: 2025,
          onChange: () => undefined,
        }),
      );
    });
    const field = container.querySelector("input");
    expect(field?.type).toBe("number");
    expect(field?.step).toBe("1");
  });

  it("enters a type with no view in one line that wraps, as text", () => {
    act(() => {
      root.render(
        createElement(ValueEditor, {
          label: "Note",
          accepts: [ref(`${EX}Unknown`)],
          value: "x",
          onChange: () => undefined,
        }),
      );
    });
    const field = container.querySelector("textarea");
    expect(field?.value).toBe("x");
    expect(field?.getAttribute("aria-multiline")).toBe("false");
  });

  it("keeps a Workflow's lifecycle, declared inputs and purpose, which the graph editor does not edit", () => {
    const declared = [
      {
        name: "subject",
        accepts: [{ type: `${EX}AnnualReport` }],
        required: true,
        default: null,
        label: "Subject",
        description: "",
        destination: "read.subject",
      },
    ];
    const content = decodeWorkflowContent({
      kind: "workflow",
      name: "Fictional review",
      description: "",
      structure: { kind: "sequence" },
      steps: [{ key: "read", role: "main", step: "step@1", start: "automatic", input_bindings: {} }],
      exports: {},
      derived_from: null,
      types: [`${EX}ReviewWorkflow`],
      lifecycle: { state: "deprecated", reason: "Fictional." },
      declared_inputs: declared,
      purpose: "edit_item",
    });
    expect(content.types).toEqual([`${EX}ReviewWorkflow`]);
    expect(content.lifecycle).toEqual({ state: "deprecated", reason: "Fictional." });
    expect(content.declared_inputs).toEqual(declared);
    expect(content.purpose).toBe("edit_item");
  });
});
