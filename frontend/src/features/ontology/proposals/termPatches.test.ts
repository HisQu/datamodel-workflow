import { describe, expect, it } from "vitest";
import type { TermDetails, TermStatement } from "../../../api/content/ontologyApi";
import {
  isAbsoluteIri,
  isLanguageTag,
  patchOfTermEdit,
  RDFS_LABEL,
  SKOS_DEFINITION,
  suggestedTermIri,
  targetModuleOf,
  turtleLiteral,
} from "./termPatches";

const EX = "http://example.invalid/fictional#";
const CORE = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const ANNOTATIONS = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b@bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";

const monkLabel: TermStatement = {
  predicate: RDFS_LABEL,
  text: "Monk",
  language: "en",
  datatype: null,
  modules: [ANNOTATIONS],
};

const details: TermDetails = {
  version: "c@1",
  term: {
    iri: `${EX}Monk`,
    kind: "class",
    labels: [],
    definitions: [],
    parents: [],
    domain: [],
    range: [],
    module: CORE,
    deprecated: false,
    replacedBy: [],
  },
  declaredIn: [CORE],
  labels: [monkLabel],
  definitions: [],
  children: [],
  restrictions: [],
  turtle: "",
  usage: [],
};

describe("term edit patches", () => {
  it("renames a label by removing the stored triple and adding one in the same language", () => {
    expect(patchOfTermEdit(`${EX}Monk`, { kind: "renameLabel", statement: monkLabel, text: "Friar" })).toEqual({
      addTurtle: `<${EX}Monk> <${RDFS_LABEL}> "Friar"@en .\n`,
      removeTurtle: `<${EX}Monk> <${RDFS_LABEL}> "Monk"@en .\n`,
    });
  });

  it("adds a definition when there is none and replaces it otherwise", () => {
    const added = patchOfTermEdit(`${EX}Monk`, {
      kind: "editDefinition",
      statement: null,
      text: "A person.",
      language: "en",
    });
    const stored: TermStatement = {
      predicate: SKOS_DEFINITION,
      text: "Old.",
      language: null,
      datatype: null,
      modules: [CORE],
    };
    const replaced = patchOfTermEdit(`${EX}Monk`, {
      kind: "editDefinition",
      statement: stored,
      text: "New.",
      language: "de",
    });

    expect(added).toEqual({ addTurtle: `<${EX}Monk> <${SKOS_DEFINITION}> "A person."@en .\n`, removeTurtle: "" });
    expect(replaced.removeTurtle).toBe(`<${EX}Monk> <${SKOS_DEFINITION}> "Old." .\n`);
    expect(replaced.addTurtle).toBe(`<${EX}Monk> <${SKOS_DEFINITION}> "New." .\n`); // keeps the stored form
  });

  it("adds a subclass as a declared, labelled class below the term", () => {
    const patch = patchOfTermEdit(`${EX}Monk`, {
      kind: "addSubclass",
      iri: `${EX}Abbot`,
      label: "Abbot",
      language: "en",
    });

    expect(patch.removeTurtle).toBe("");
    expect(patch.addTurtle.split("\n").filter(Boolean)).toEqual([
      `<${EX}Abbot> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <http://www.w3.org/2002/07/owl#Class> .`,
      `<${EX}Abbot> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <${EX}Monk> .`,
      `<${EX}Abbot> <${RDFS_LABEL}> "Abbot"@en .`,
    ]);
  });

  it("goes into the project's own module holding the replaced statement, else the declaring module", () => {
    const own = new Set([CORE, ANNOTATIONS]);
    expect(targetModuleOf(details, { kind: "renameLabel", statement: monkLabel, text: "Friar" }, own)).toBe(
      ANNOTATIONS,
    );
    expect(targetModuleOf(details, { kind: "addLabel", text: "Mönch", language: "de" }, own)).toBe(CORE);
  });

  it("goes nowhere where only an inherited module holds the statement (D-08, Sol r2)", () => {
    // The project declares the term; its pinned library supplies the label.
    expect(
      targetModuleOf(details, { kind: "renameLabel", statement: monkLabel, text: "Friar" }, new Set([CORE])),
    ).toBeNull();
    expect(targetModuleOf(details, { kind: "addLabel", text: "Mönch", language: "de" }, new Set([CORE]))).toBe(CORE);
  });
});

describe("Turtle terms", () => {
  it("escapes literals as the canonical form does and keeps datatypes", () => {
    expect(turtleLiteral('Say "hi"\\\n\tnow\u0001', null, null)).toBe('"Say \\"hi\\"\\\\\\n\\tnow\\u0001"');
    expect(turtleLiteral("01", null, "http://www.w3.org/2001/XMLSchema#integer")).toBe(
      '"01"^^<http://www.w3.org/2001/XMLSchema#integer>',
    );
  });

  it("accepts only absolute IRIs and well-formed language tags", () => {
    expect(isAbsoluteIri(`${EX}Abbot`)).toBe(true);
    expect(isAbsoluteIri("Abbot")).toBe(false);
    expect(isAbsoluteIri(`${EX}Ab bot`)).toBe(false);
    expect(isAbsoluteIri(`${EX}<Abbot>`)).toBe(false);
    expect(() => patchOfTermEdit("relative", { kind: "addLabel", text: "x", language: null })).toThrow();
    expect(isLanguageTag("de-CH")).toBe(true);
    expect(isLanguageTag("de CH")).toBe(false);
  });

  it("suggests a free IRI in the namespace of the parent", () => {
    expect(suggestedTermIri(`${EX}Monk`, "Prior of the abbey", new Set())).toBe(`${EX}PriorOfTheAbbey`);
    expect(suggestedTermIri("http://example.invalid/terms/Monk", "Äbtissin", new Set())).toBe(
      "http://example.invalid/terms/Abtissin",
    );
    expect(suggestedTermIri(`${EX}Monk`, "Abbot", new Set([`${EX}Abbot`, `${EX}Abbot2`]))).toBe(`${EX}Abbot3`);
    expect(suggestedTermIri(`${EX}Monk`, "1st order", new Set())).toBe(`${EX}C1stOrder`);
  });
});
