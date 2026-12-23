import { enumMembers, type ApiSchema } from "../apiSchema";
import {
  readArray,
  readBoolean,
  readLiteral,
  readObject,
  readOneOf,
  readString,
  readStringRecord,
  type JsonObject,
} from "../http/jsonDecoding";

type Served = ApiSchema<"CompetencyQuestionContent">;
export type ExpectedResult = Served["expected_result"] & object;

/**
 * What a competency question holds, as module B defines it (`item_contents.py`, content.md D-10), whole: a save
 * replaces the question, so what is not read here would be lost. Every member the server serves has one here, so a
 * new one fails the type check of `decodeQuestionContent` until it is read. What of it a page shows is the page's to
 * say.
 */
export interface QuestionContent extends Omit<Required<Served>, "kind" | "graph"> {
  /** What the query asks; `null` where the server leaves it out, which is its default. */
  readonly graph: Served["graph"] | null;
}

/** Whether a person edits a member in the question's form, or a save keeps it as stored: a new one fails here too. */
type MemberUse<Use extends Readonly<Record<keyof Served, "edited" | "kept">>> = Use;
type QuestionMembers = MemberUse<{
  kind: "kept";
  question: "edited";
  example_answer: "edited";
  sparql: "edited";
  expected_result: "edited";
  test_data: "edited";
  inference: "edited";
  tags: "edited";
  /** Which checks ask it: an edit would move it between the data model's and the process schemas'. */
  graph: "kept";
  folded: "kept";
  /** The import recognises a question by its ID in the system it came from. */
  provenance: "kept";
}>;
export type EditedQuestion = Pick<
  QuestionContent,
  { [Member in keyof QuestionMembers]: QuestionMembers[Member] extends "edited" ? Member : never }[keyof Served]
>;

/** The question as a save writes it; the graph it asks is left out where it is stored without one. */
export function questionItem({ graph, ...content }: QuestionContent): Served {
  return { kind: "competency_question", ...content, ...(graph === null ? {} : { graph }) } as Served;
}

export const INFERENCE_MODES = enumMembers<Served["inference"]>({ none: true, owl_2_rl: true });
const CHECKED_GRAPHS = enumMembers<Served["graph"]>({ model: true, process: true });
const EXPECTED_KINDS = enumMembers<ExpectedResult["kind"]>({
  boolean: true,
  at_least_one_solution: true,
  solutions: true,
});

export function decodeQuestionContent(value: unknown): QuestionContent {
  const content = readObject(value, "competency question");
  return {
    question: readString(content, "question"),
    example_answer: textWhenServed(content, "example_answer"),
    sparql: textWhenServed(content, "sparql"),
    expected_result: whenServed(content, "expected_result", readExpectedResult),
    inference: readOneOf(content, "inference", INFERENCE_MODES),
    graph: whenServed(content, "graph", () => readOneOf(content, "graph", CHECKED_GRAPHS)),
    test_data: textWhenServed(content, "test_data"),
    tags: readArray(content["tags"], "tags", (tag) => readString({ tag }, "tag")),
    folded: readArray(content["folded"] ?? [], "folded questions", (value) => {
      const folded = readObject(value, "folded question");
      return {
        item_id: readString(folded, "item_id"),
        question: readString(folded, "question"),
        provenance: whenServed(folded, "provenance", readProvenance),
      } satisfies Required<ApiSchema<"FoldedQuestion">>;
    }),
    provenance: whenServed(content, "provenance", readProvenance),
  };
}

function readProvenance(value: unknown): Required<ApiSchema<"QuestionProvenance">> {
  const source = readObject(value, "provenance");
  return {
    source_system: readLiteral(source, "source_system", "CQ Manager"),
    export_date: readString(source, "export_date"),
    original_id: readString(source, "original_id"),
    source_fields: readStringRecord(source, "source_fields"),
  };
}

/** Every member of each kind of result, so that one the server adds, optional or not, fails the type check here. */
type Whole<T> = T extends unknown ? Required<T> : never;

function readExpectedResult(value: unknown): Whole<ExpectedResult> {
  const expected = readObject(value, "expected result");
  const kind = readOneOf(expected, "kind", EXPECTED_KINDS);
  switch (kind) {
    case "boolean":
      return { kind, value: readBoolean(expected, "value") };
    case "at_least_one_solution":
      return { kind };
    case "solutions":
      return {
        kind,
        variables: readArray(expected["variables"], "variables", (name) => readString({ name }, "name")),
        rows: readArray(expected["rows"], "rows", (row) =>
          readArray(row, "row", (term) => (term === null ? null : readString({ term }, "term"))),
        ),
      };
  }
}

/** A member the server leaves out or sends as `null` where the question has none. */
function whenServed<T>(content: JsonObject, member: string, read: (value: unknown) => T): T | null {
  const value = content[member];
  return value === undefined || value === null ? null : read(value);
}

function textWhenServed(content: JsonObject, member: string): string | null {
  return whenServed(content, member, () => readString(content, member));
}
