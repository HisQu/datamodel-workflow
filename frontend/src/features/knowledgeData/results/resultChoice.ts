import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";

/** The answers of an acceptance step: its part `choice` (ADR-0026 slice 3a). */
export type ResultChoice = "accept" | "reject";

/** The accept or reject decision a result holds, last, if it does. */
export function recordedDecision(extraction: Pick<Extraction, "decisions">): { kind: ResultChoice; comment: string } | undefined {
  const last = extraction.decisions.at(-1);
  return last !== undefined && (last.kind === "accept" || last.kind === "reject") ? { kind: last.kind, comment: last.comment } : undefined;
}

/**
 * The decision every part of an assembled vita holds, if they hold the same one: one answer
 * decides them all, so one recorded decision is the vita's (E4).
 */
export function recordedVitaDecision(parts: readonly Pick<Extraction, "decisions">[]): { kind: ResultChoice; comment: string } | undefined {
  const decisions = parts.map(recordedDecision);
  const first = decisions[0];
  return first !== undefined && decisions.every((decision) => decision?.kind === first.kind && decision.comment === first.comment) ? first : undefined;
}
