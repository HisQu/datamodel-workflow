import type { ClassExpression } from "../../../api/content/classDefinitionDecoders";

/**
 * A class expression in words, Manchester-like ("benefice and (has office some one of {canon, senior canon})"), every term
 * by its label (3 Dec, IM-DATA-MODEL: a changed definition reads as the definition, never as statements about "ein
 * Axiom"). Pure: `words` translates the connectives (`reviews.definition.words.*`), `name` names a term.
 */
export type ExpressionWords = (key: string, values: Readonly<Record<string, string>>) => string;

export function classExpressionText(expression: ClassExpression, name: (iri: string) => string, words: ExpressionWords): string {
  const part = (operand: ClassExpression) => (COMPOUND.has(operand.kind) ? `(${classExpressionText(operand, name, words)})` : classExpressionText(operand, name, words));
  const filler = () => (expression.operands[0] === undefined ? "" : part(expression.operands[0]));
  const property = expression.onProperty === null ? "" : name(expression.onProperty);
  switch (expression.kind) {
    case "named":
      return name(expression.iri ?? "");
    case "literal": {
      // A value in another language or of another type is another value, so it says which.
      const qualifier = expression.language ?? (expression.datatype === null ? null : name(expression.datatype));
      return `“${expression.text ?? ""}”${qualifier === null ? "" : ` (${qualifier})`}`;
    }
    case "and":
    case "or":
      return expression.operands.map(part).join(` ${words(expression.kind, {})} `);
    case "not":
      return words("not", { operand: filler() });
    case "one_of":
      return words("one_of", { members: `{${expression.operands.map(part).join(", ")}}` });
    case "some":
    case "only":
    case "value":
      return words(expression.kind, { property, filler: filler() });
    case "min":
    case "max":
    case "exactly":
      return words(expression.kind, { property, count: String(expression.cardinality ?? 0), filler: filler() }).trim();
    case "unreadable":
      return words("unreadable", {});
  }
}

/** Kinds that read as several words, so a part of another expression gets brackets. */
const COMPOUND: ReadonlySet<ClassExpression["kind"]> = new Set(["and", "or", "not", "some", "only", "value", "min", "max", "exactly"]);
