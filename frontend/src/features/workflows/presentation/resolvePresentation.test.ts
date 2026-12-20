import { describe, expect, it } from "vitest";
import { literalType } from "../../../api/content/processTerms";
import type { TypeLineage } from "../../../api/content/typeLineage";
import { processVocabulary } from "../../../api/generated/processVocabulary";
import type { Presentation } from "./presentations";
import { resolvePresentation } from "./resolvePresentation";

const P = processVocabulary.namespace;
const EX = "https://example.org/fictional/reports#";
const INTEGER = literalType("integer");
const DECIMAL = literalType("decimal");

/** As module B gives it: `ex:AnnualReport ⊑ dmwp:Document ⊑ dmwp:CorpusEntry ⊑ dmwp:Data`. */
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

/** `ex:AuditedReport ⊑ ex:AnnualReport, ex:SignedDocument`, both `⊑ dmwp:Document`. */
const AUDITED_REPORT: TypeLineage = {
  type: `${EX}AuditedReport`,
  base: `${P}Document`,
  classes: [
    { iri: `${EX}AuditedReport`, extends: [`${EX}AnnualReport`, `${EX}SignedDocument`, `${P}Document`, `${P}Data`] },
    { iri: `${EX}AnnualReport`, extends: [`${P}Document`, `${P}Data`] },
    { iri: `${EX}SignedDocument`, extends: [`${P}Document`, `${P}Data`] },
    { iri: `${P}Document`, extends: [`${P}Data`] },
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

describe("resolvePresentation (ADR-0032 D8)", () => {
  it("shows a subtype with its parent's view, the nearest one", () => {
    const resolved = resolvePresentation(ANNUAL_REPORT, "inspect");
    expect(resolved?.presentation.target).toBe(`${P}Document`);
    expect(resolved?.presentation.view).toBe("threadBinding");
    expect(resolved?.via).toBe("base");
  });

  it("enters a scalar subtype in its nearest ancestor's field, not a parent's further up", () => {
    const resolved = resolvePresentation(FISCAL_YEAR, "edit");
    expect(resolved?.presentation.view).toBe("integer");
  });

  it("prefers the type's own view to any ancestor's", () => {
    const own: Presentation = { target: `${EX}AnnualReport`, operation: "inspect", view: "item" };
    const registry: Presentation[] = [{ target: `${P}Document`, operation: "inspect", view: "threadBinding" }, own];
    expect(resolvePresentation(ANNUAL_REPORT, "inspect", registry)).toEqual({
      presentation: own,
      via: "own",
      tied: [],
    });
  });

  it("takes the base's view where two incomparable ancestors tie, never the registry order", () => {
    const registry: Presentation[] = [
      { target: `${EX}SignedDocument`, operation: "inspect", view: "item" },
      { target: `${EX}AnnualReport`, operation: "inspect", view: "item" },
      { target: `${P}Document`, operation: "inspect", view: "threadBinding" },
    ];
    const resolved = resolvePresentation(AUDITED_REPORT, "inspect", registry);
    expect(resolved?.presentation.target).toBe(`${P}Document`);
    expect(resolved?.via).toBe("base");
    expect(resolved?.tied).toEqual([`${EX}AnnualReport`, `${EX}SignedDocument`]);
  });

  it("takes an explicit preference where ancestors tie", () => {
    const registry: Presentation[] = [
      { target: `${EX}SignedDocument`, operation: "inspect", view: "item" },
      { target: `${EX}AnnualReport`, operation: "inspect", view: "item" },
      { target: `${P}Document`, operation: "inspect", view: "threadBinding" },
    ];
    const resolved = resolvePresentation(AUDITED_REPORT, "inspect", registry, {
      [`${EX}AuditedReport`]: `${EX}SignedDocument`,
    });
    expect(resolved?.presentation.target).toBe(`${EX}SignedDocument`);
    expect(resolved?.via).toBe("ancestor");
  });

  it("has no view where neither the type, an ancestor nor its base has one", () => {
    const unknown: TypeLineage = { type: `${EX}Thing`, base: null, classes: [{ iri: `${EX}Thing`, extends: [] }] };
    expect(resolvePresentation(unknown, "edit")).toBeNull();
    expect(resolvePresentation(ANNUAL_REPORT, "edit")).toBeNull();
  });
});
