import { describe, expect, it } from "vitest";
import type { ClassExpression } from "../../../api/content/classDefinitionDecoders";
import { classExpressionText } from "./classExpressionText";

/**
 * 3 Dec (IM-DATA-MODEL): a changed definition reads as the definition, with labels, never as blank nodes. Fictional terms;
 * the connectives come from the caller (here English words), so a German page reads in German.
 */
const WORDS: Readonly<Record<string, string>> = {
  and: "and",
  or: "or",
  not: "not {{operand}}",
  one_of: "one of {{members}}",
  some: "{{property}} some {{filler}}",
  value: "{{property}} value {{filler}}",
  min: "{{property}} at least {{count}} {{filler}}",
  unreadable: "(not readable)",
};
const words = (key: string, values: Readonly<Record<string, string>>) => (WORDS[key] ?? key).replace(/\{\{(\w+)\}\}/g, (_, name: string) => values[name] ?? "");
const LABELS: Readonly<Record<string, string>> = { "ex:Living": "benefice", "ex:hasOffice": "has office", "ex:canon": "canon", "ex:senior": "senior canon" };
const name = (iri: string) => LABELS[iri] ?? iri;

const NONE = { iri: null, text: null, language: null, datatype: null, onProperty: null, cardinality: null, operands: [] } as const;
const named = (iri: string): ClassExpression => ({ ...NONE, kind: "named", iri });
const node = (kind: ClassExpression["kind"], operands: readonly ClassExpression[], onProperty: string | null = null, cardinality: number | null = null): ClassExpression => ({
  ...NONE,
  kind,
  onProperty,
  cardinality,
  operands,
});

describe("classExpressionText", () => {
  it("reads a widened definition with labels and brackets where parts nest", () => {
    const before = node("and", [named("ex:Living"), node("value", [named("ex:canon")], "ex:hasOffice")]);
    const after = node("and", [named("ex:Living"), node("some", [node("one_of", [named("ex:canon"), named("ex:senior")])], "ex:hasOffice")]);

    expect(classExpressionText(before, name, words)).toBe("benefice and (has office value canon)");
    expect(classExpressionText(after, name, words)).toBe("benefice and (has office some one of {canon, senior canon})");
  });

  it("names a part it cannot read instead of leaving it out", () => {
    expect(classExpressionText(node("and", [named("ex:Living"), node("unreadable", [])]), name, words)).toBe("benefice and (not readable)");
  });

  it("reads a cardinality without a class", () => {
    expect(classExpressionText(node("min", [], "ex:hasOffice", 2), name, words)).toBe("has office at least 2");
  });

  it("says a value's language or type, since another one is another value", () => {
    const title = (language: string | null, datatype: string | null) => node("value", [{ ...NONE, kind: "literal", text: "Propst", language, datatype }], "ex:hasOffice");

    expect(classExpressionText(title("nl", null), name, words)).toBe("has office value “Propst” (nl)");
    expect(classExpressionText(title(null, "ex:Living"), name, words)).toBe("has office value “Propst” (benefice)");
    expect(classExpressionText(title(null, null), name, words)).toBe("has office value “Propst”");
  });
});
