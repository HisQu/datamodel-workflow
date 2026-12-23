import type { ThreadEntry, ToolTurnFinishedPayload, TurnFinishedPayload } from "../../../api/threads/liveMessages";

/**
 * Why a completed turn's answer is not whole, by the stop reason it recorded (ACP `StopReason`, CN-6): an agent's limit,
 * a refusal, or the turn's time limit, after which the server handed in its last checked draft (threads.md T-3b).
 */
export type IncompleteReason = "max_tokens" | "max_turn_requests" | "refusal" | "time_limit";

const INCOMPLETE: ReadonlySet<string> = new Set<IncompleteReason>([
  "max_tokens",
  "max_turn_requests",
  "refusal",
  "time_limit",
]);

/** The reason a completed turn stopped short; `null` for a whole answer, and for a turn that failed or was stopped. */
export function incompleteReasonOf(
  payload: Pick<TurnFinishedPayload, "outcome" | "stop_reason">,
): IncompleteReason | null {
  const reason = payload.stop_reason;
  return payload.outcome === "completed" && reason !== null && INCOMPLETE.has(reason)
    ? (reason as IncompleteReason)
    : null;
}

/**
 * How a failed step's latest attempt ended, so the step says why: its turn recorded a problem, it was stopped, or it
 * completed without the step's required output (module C's `output_missing`, threads.md T-7), perhaps because it
 * stopped short. `null` while that attempt's result is not in the log held.
 */
export type FailedAttempt =
  | { readonly kind: "problem" }
  | { readonly kind: "stopped" }
  | { readonly kind: "noOutput"; readonly incomplete: IncompleteReason | null };

export function failedAttemptOf(entries: readonly ThreadEntry[], requestEntry: number | null): FailedAttempt | null {
  if (requestEntry === null) return null;
  const finished = entries.find(
    (entry) =>
      (entry.payload.kind === "turn_finished" || entry.payload.kind === "tool_turn_finished") &&
      entry.payload.request_entry === requestEntry,
  );
  if (finished === undefined) return null;
  const payload = finished.payload as TurnFinishedPayload | ToolTurnFinishedPayload;
  switch (payload.outcome) {
    case "failed":
      return { kind: "problem" };
    case "cancelled":
      return { kind: "stopped" };
    case "completed":
      return { kind: "noOutput", incomplete: payload.kind === "turn_finished" ? incompleteReasonOf(payload) : null };
  }
}
