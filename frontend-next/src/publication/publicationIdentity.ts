import type { PublicationReadiness } from "./types";
import type { AskDecision } from "./reviewDecisions";
import type { SelectDecision } from "./reviewDecisions";
export function publicationIdentity(readiness: PublicationReadiness, answers: Record<string, AskDecision>,
  selectAnswers: Record<string, SelectDecision>, fixtureAsk: Record<string, AskDecision>,
  fixtureSelect: Record<string, SelectDecision>, shapeRevision: string,
  currentAsk: Record<string, AskDecision>, currentSelect: Record<string, SelectDecision>): string {
  return JSON.stringify([readiness.expected_head_sha, readiness.expected_revision,
    readiness.draft_item_id, readiness.draft_revision, readiness.questions, readiness.existing_questions,
    answers, selectAnswers, currentAsk, currentSelect, fixtureAsk, fixtureSelect, shapeRevision]);
}

