// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { decodeWorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { literalType } from "../../../api/content/processTerms";
import { OPEN_DOMAIN, type PlannedInput } from "../../../api/content/stepPlans";
import type { TypeLineage } from "../../../api/content/typeLineage";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import { processVocabulary } from "../../../api/generated/processVocabulary";
import i18n from "../../../i18n";
import ValueEditor from "../../threads/stepPlans/ValueEditor";
import { plannedCardFacts } from "../inputCards/inputCardFacts";

/**
 * A project's subtype shown with its parent's view (ADR-0032 D8): the card says which view and
 * that only the subtype fits; a scalar subtype is entered in its base's field; and the editor
 * keeps what it does not edit. Fictional types only.
 */

const P = processVocabulary.namespace;
const EX = "https://example.org/fictional/reports#";
const INTEGER = literalType("integer");
const DECIMAL = literalType("decimal");
const ref = (type: string): DataTypeRef => ({ type, many: false, segmentType: null, holds: [] });

const ANNUAL_REPORT: TypeLineage = {
  type: `${EX}AnnualReport`,
  base: `${P}Document`,
  classes: [
    { iri: `${EX}AnnualReport`, extends: [`${P}Document`, `${P}CorpusEntry`, `${P}Data`] },
    { iri: `${P}Document`, extends: [`${P}CorpusEntry`, `${P}Data`] },
    { iri: `${P}CorpusEntry`, extends: [`${P}Data`] },
    { iri: `${P}Data`, extends: [] },
  ],
};
const FISCAL_YEAR: TypeLineage = {
  type: `${EX}FiscalYear`,
  base: INTEGER,
  classes: [
    { iri: `${EX}FiscalYear`, extends: [INTEGER, DECIMAL] },
    { iri: INTEGER, extends: [DECIMAL] },
    { iri: DECIMAL, extends: [] },
  ],
};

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
    lineages: [ANNUAL_REPORT],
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
    const facts = plannedCardFacts(planned({ accepts: [ref(`${P}Document`)], lineages: [] }), null, i18n.t.bind(i18n));
    expect(facts.shownAs).toBeNull();
  });

  it("enters a fiscal year, a subtype of xsd:integer, in a whole-number field", () => {
    act(() => {
      root.render(
        createElement(ValueEditor, {
          label: "Year",
          accepts: [ref(`${EX}FiscalYear`)],
          lineages: [FISCAL_YEAR],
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
