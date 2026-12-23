import { enumMembers, type ApiSchema } from "../apiSchema";
import {
  readArray,
  readBoolean,
  readLiteral,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";

type Served = ApiSchema<"CompetencyQuestionContent">;
export type ExpectedResult = Served["expected_result"] & object;

/**
 * What a competency question holds, as module B defines it (`item_contents.py`, content.md D-10). Every member the
 * server serves has one here, so a new one fails the type check of `decodeQuestionContent` until it is read. Where it
 * came from is its source and date; that system's own ID and columns stay in the stored file (P-F).
 */
export interface QuestionContent extends Omit<Required<Served>, "kind" | "folded" | "graph" | "provenance"> {
  /** The questions folded into this one: two may have the same words, so each keeps its ID, which no page shows. */
  readonly folded: readonly Pick<ApiSchema<"FoldedQuestion">, "item_id" | "question">[];
  /** What the query asks; `null` where the server leaves it out, which is its default. */
  readonly graph: Served["graph"] | null;
  readonly provenance: Pick<ApiSchema<"QuestionProvenance">, "source_system" | "export_date"> | null;
}

const INFERENCE_MODES = enumMembers<Served["inference"]>({ none: true, owl_2_rl: true });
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
      return { item_id: readString(folded, "item_id"), question: readString(folded, "question") };
    }),
    provenance: whenServed(content, "provenance", (value) => {
      const source = readObject(value, "provenance");
      return {
        source_system: readLiteral(source, "source_system", "CQ Manager"),
        export_date: readString(source, "export_date"),
      };
    }),
  };
}

function readExpectedResult(value: unknown): ExpectedResult {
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
