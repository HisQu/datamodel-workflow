import { expect, it } from "vitest";
import { decodeQuestionContent } from "./questionContent";

const WORDS_ALONE = {
  kind: "competency_question",
  question: "Which persons are named?",
  sparql: null,
  example_answer: null,
  expected_result: null,
  inference: "none",
  tags: [],
};

// Spec: content.md D-10: only the words are required, and a member left out of the file (graph, test data, folded
// questions, provenance) is one the question has none of. Fictional questions.
it("reads a question with its words alone", () => {
  const { kind: _kind, ...words } = WORDS_ALONE;
  expect(decodeQuestionContent(WORDS_ALONE)).toEqual({
    ...words,
    graph: null,
    test_data: null,
    folded: [],
    provenance: null,
  });
});

it("reads the exact results a question must give, an unbound place as none, and where it was imported from", () => {
  const expected = { kind: "solutions", variables: ["person", "name"], rows: [["<urn:ortwin>", null]] };
  const origin = {
    source_system: "CQ Manager",
    export_date: "2026-10-20",
    original_id: "fictional-1",
    source_fields: { Author: "Fictional Curator" },
  };
  const folded = { item_id: "0192f0c6-0000-7000-8000-0000000000e1", question: "Who is named?" };
  const read = decodeQuestionContent({
    ...WORDS_ALONE,
    expected_result: expected,
    folded: [{ ...folded, provenance: origin }, folded],
    provenance: origin,
  });
  expect(read.expected_result).toEqual(expected);
  // Whole, with the other system's own ID and columns: a save replaces the question, and an import knows it by them.
  expect(read.folded).toEqual([
    { ...folded, provenance: origin },
    { ...folded, provenance: null },
  ]);
  expect(read.provenance).toEqual(origin);
});
