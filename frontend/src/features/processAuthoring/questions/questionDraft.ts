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
  // A blank query is none, so clearing one takes its answer with it; one stored blank stays until it is touched.
  const sparql = edited.sparql !== stored.sparql && isBlank(edited.sparql) ? null : edited.sparql;
  return {
    ...stored,
    ...edited,
    example_answer: isBlank(edited.example_answer) ? blankAsStored(stored.example_answer) : edited.example_answer,
    sparql,
    expected_result: sparql === null ? null : edited.expected_result,
    tags: edited.tags.filter((tag) => tag.trim() !== ""),
  };
}

function isBlank(text: string | null): boolean {
  return text === null || text.trim() === "";
}

/** No answer, in the way the question was stored: blank where it held a blank one, which no page tells from none. */
function blankAsStored(stored: string | null): string | null {
  return isBlank(stored) ? stored : null;
}
