import { describe, expect, it } from "vitest";
import type { ClassExpression } from "../../../api/content/classDefinitionDecoders";
import englishReviews from "../../../i18n/locales/en/reviews.json";
import germanReviews from "../../../i18n/locales/de/reviews.json";
import { classExpressionText } from "./classExpressionText";

/**
 * 3 Dec (IM-DATA-MODEL): a changed definition reads as the definition, with labels, never as blank nodes. Fictional
 * terms, read with the page's own en and de templates (`reviews.definition.words`), so a wording regression fails here.
 */
type Templates = Readonly<Record<string, string>>;
const wordsOf = (templates: Templates) => (key: string, values: Readonly<Record<string, string>>) =>
  (templates[key] ?? key).replace(/\{\{(\w+)\}\}/g, (_, slot: string) => values[slot] ?? "");
const words = wordsOf(englishReviews.definition.words);
const LABELS: Readonly<Record<string, string>> = {
  "ex:Living": "benefice",
  "ex:hasOffice": "has office",
  "ex:Office": "office",
  "ex:canon": "canon",
  "ex:senior": "senior canon",
};
const GERMAN: Readonly<Record<string, string>> = {
  "ex:Living": "Pfründe",
  "ex:hasOffice": "hat Amt",
  "ex:Office": "Amt",
  "ex:canon": "Kanoniker",
  "ex:senior": "Seniorkanoniker",
};
const name = (iri: string) => LABELS[iri] ?? iri;

const NONE = {
  iri: null,
  text: null,
  language: null,
  datatype: null,
  onProperty: null,
  cardinality: null,
  operands: [],
} as const;
const named = (iri: string): ClassExpression => ({ ...NONE, kind: "named", iri });
const node = (
  kind: ClassExpression["kind"],
  operands: readonly ClassExpression[],
  onProperty: string | null = null,
  cardinality: number | null = null,
): ClassExpression => ({
  ...NONE,
  kind,
  onProperty,
  cardinality,
  operands,
});

describe("classExpressionText", () => {
  it("reads a widened definition with labels and brackets where parts nest", () => {
    const before = node("and", [named("ex:Living"), node("value", [named("ex:canon")], "ex:hasOffice")]);
    const after = node("and", [
      named("ex:Living"),
      node("some", [node("one_of", [named("ex:canon"), named("ex:senior")])], "ex:hasOffice"),
    ]);

    expect(classExpressionText(before, name, words)).toBe("benefice and (has office value canon)");
    expect(classExpressionText(after, name, words)).toBe(
      "benefice and (has office at least one of {canon, senior canon})",
    );
    // reads a cardinality without a class.
    expect(classExpressionText(node("min", [], "ex:hasOffice", 2), name, words)).toBe("has office at least 2");
  });

  // Sol r2 P2: "at least one of" belongs to an enumeration only; some of a class reads as membership, in both languages.
  it("reads some of a class as membership and some of an enumeration as its members", () => {
    const ofClass = node("some", [named("ex:Office")], "ex:hasOffice");
    const ofMembers = node("some", [node("one_of", [named("ex:canon"), named("ex:senior")])], "ex:hasOffice");
    const german = wordsOf(germanReviews.definition.words);
    const inGerman = (iri: string) => GERMAN[iri] ?? iri;

    expect(classExpressionText(ofClass, name, words)).toBe("has office at least one office");
    expect(classExpressionText(ofClass, inGerman, german)).toBe("hat Amt mindestens ein Amt");
    expect(classExpressionText(ofMembers, inGerman, german)).toBe(
      "hat Amt mit mindestens einem aus {Kanoniker, Seniorkanoniker}",
    );
    expect(classExpressionText(node("one_of", [named("ex:canon")]), name, words)).toBe("one of {canon}");
  });

  it("names a part it cannot read instead of leaving it out", () => {
    expect(classExpressionText(node("and", [named("ex:Living"), node("unreadable", [])]), name, words)).toBe(
      `benefice and ${words("unreadable", {})}`,
    );
  });

  it("says a value's language or type, since another one is another value", () => {
    const title = (language: string | null, datatype: string | null) =>
      node("value", [{ ...NONE, kind: "literal", text: "Propst", language, datatype }], "ex:hasOffice");

    expect(classExpressionText(title("nl", null), name, words)).toBe("has office value “Propst” (nl)");
    expect(classExpressionText(title(null, "ex:Living"), name, words)).toBe("has office value “Propst” (benefice)");
    expect(classExpressionText(title(null, null), name, words)).toBe("has office value “Propst”");
  });
});
