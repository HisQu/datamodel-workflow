import { enumMembers, type ApiSchema } from "../apiSchema";
import {
  readArray,
  readNullableInteger,
  readNullableString,
  readObject,
  readOneOf,
  type JsonObject,
} from "../http/jsonDecoding";
import { readTermLabel, type TermLabel } from "./ontologyApi";

/**
 * A class's definition as nested class expressions, as module B reads it (`content/ontology/class_expressions.py`, the one
 * reader): what makes something a member of the class, before and after a change, with the labels of every term it names.
 */

export type ExpressionKind = ApiSchema<"ExpressionKind">;
export type ClassAxiom = ApiSchema<"ClassAxiom">;

const EXPRESSION_KINDS = enumMembers<ExpressionKind>({
  named: true,
  literal: true,
  and: true,
  or: true,
  not: true,
  one_of: true,
  some: true,
  only: true,
  value: true,
  min: true,
  max: true,
  exactly: true,
  unreadable: true,
});
const CLASS_AXIOMS = enumMembers<ClassAxiom>({ subclass_of: true, equivalent_class: true });

export interface ClassExpression {
  readonly kind: ExpressionKind;
  readonly iri: string | null;
  readonly text: string | null;
  /** For a literal in a language: its tag. */
  readonly language: string | null;
  /** For a typed literal: its datatype, other than a plain or language string's. */
  readonly datatype: string | null;
  readonly onProperty: string | null;
  readonly cardinality: number | null;
  readonly operands: readonly ClassExpression[];
}

export interface DefinitionStatement {
  readonly axiom: ClassAxiom;
  readonly expression: ClassExpression;
}

export interface ClassDefinition {
  readonly statements: readonly DefinitionStatement[];
  /** By IRI: the labels of every term the statements name. */
  readonly labels: Readonly<Record<string, readonly TermLabel[]>>;
}

/** `null` on a side where the class has no axioms. */
export interface DefinitionChange {
  readonly before: ClassDefinition | null;
  readonly after: ClassDefinition | null;
}

function readExpression(value: unknown): ClassExpression {
  const body = readObject(value, "class expression");
  return {
    kind: readOneOf(body, "kind", EXPRESSION_KINDS),
    iri: readNullableString(body, "iri"),
    text: readNullableString(body, "text"),
    language: readNullableString(body, "language"),
    datatype: readNullableString(body, "datatype"),
    onProperty: readNullableString(body, "on_property"),
    cardinality: readNullableInteger(body, "cardinality"),
    operands: readArray(body["operands"], "operands", readExpression),
  };
}

function readDefinition(value: unknown): ClassDefinition | null {
  if (value === null) return null;
  const body = readObject(value, "class definition");
  const labels = readObject(body["labels"], "labels");
  return {
    statements: readArray(body["statements"], "statements", (item) => {
      const statement = readObject(item, "statement");
      return {
        axiom: readOneOf(statement, "axiom", CLASS_AXIOMS),
        expression: readExpression(statement["expression"]),
      };
    }),
    labels: Object.fromEntries(
      Object.entries(labels).map(([iri, found]) => [iri, readArray(found, "labels", readTermLabel)]),
    ),
  };
}

/** By term IRI; a server from before it sends none. */
export function readDefinitionChanges(body: JsonObject): Readonly<Record<string, DefinitionChange>> {
  if (body["definitions"] === undefined) return {};
  const definitions = readObject(body["definitions"], "definitions");
  return Object.fromEntries(
    Object.entries(definitions).map(([iri, value]) => {
      const change = readObject(value, "definition change");
      return [iri, { before: readDefinition(change["before"]), after: readDefinition(change["after"]) }];
    }),
  );
}
