import type { EditedQuestion, QuestionContent } from "../../../api/content/questionContent";

/** A question as its form edits it: what was stored when it opened, and what is typed, a blank text as typed. */
export interface QuestionDraft {
  readonly stored: QuestionContent;
  readonly edited: EditedQuestion;
}

export function questionDraft(stored: QuestionContent): QuestionDraft {
  const { question, example_answer, sparql, expected_result, test_data, inference, tags } = stored;
  return { stored, edited: { question, example_answer, sparql, expected_result, test_data, inference, tags } };
}

/**
 * The question the draft saves: what the form does not edit stays as stored. An expected answer needs a query (D-10):
 * without one it is not saved, and it is there again once a query is.
 */
export function questionOf({ stored, edited }: QuestionDraft): QuestionContent {
  const sparql = textOrNone(edited.sparql, stored.sparql);
  return {
    ...stored,
    ...edited,
    example_answer: textOrNone(edited.example_answer, stored.example_answer),
    sparql,
    expected_result: sparql === null ? null : edited.expected_result,
    tags: edited.tags.filter((tag) => tag.trim() !== ""),
  };
}

/** A blank text says the question has none, in the way it was stored: a question stored with a blank one keeps that. */
function textOrNone(typed: string | null, stored: string | null): string | null {
  if (typed?.trim() !== "") return typed;
  return stored?.trim() === "" ? stored : null;
}
