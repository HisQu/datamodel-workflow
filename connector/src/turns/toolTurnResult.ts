import type { ToolJournalTurnRecord } from "../journal/journalTypes.js";
import { turnInputDigest } from "../protocol/canonicalJson.js";
import { protocolTimestamp } from "../protocol/identifiers.js";
import type { Problem, ToolRuntimeIdentity, ToolRunUsage, ToolTurnFinished, ToolTurnStart, ToolValue } from "../protocol/messages.js";
import { createProblem } from "../protocol/problems.js";
import type { JsonValue, ToolRunOutcome } from "../tools/toolRunTypes.js";

const noUsage: ToolRunUsage = {
  records: [],
  total: { input_tokens: null, output_tokens: null, cached_input_tokens: null, reasoning_tokens: null, cost: null },
};

export interface ToolTurnConclusion {
  readonly turn: ToolTurnStart;
  /** `null` when the connector itself failed around the run. */
  readonly outcome: ToolRunOutcome | null;
  readonly runtime: ToolRuntimeIdentity;
  readonly startMessageId: string;
  readonly startedAt: Date;
  readonly finishedAt?: Date;
}

type Ending =
  | { readonly outcome: "completed"; readonly outputs: Record<string, ToolValue> }
  | { readonly outcome: "cancelled" }
  | { readonly outcome: "failed"; readonly problem: Problem };

/**
 * The `turn.finished` payload of a tool turn (processes.md P-6). Every declared output, and
 * no other, comes back as a value of its declared kind with its digest; anything else
 * fails the turn. A tool that calls no model contacts no provider. A run the connector
 * stopped (a cancel, or the connector stopping) is `cancelled`.
 */
export function toolTurnFinished(conclusion: ToolTurnConclusion): ToolTurnFinished {
  const ending = endingOf(conclusion);
  return {
    turn_id: conclusion.turn.turn_id,
    attempt: conclusion.turn.attempt,
    outcome: ending.outcome,
    tool_run: {
      runtime: conclusion.runtime,
      run_digest: conclusion.turn.tool.run_digest,
      memoized: false,
      outputs: ending.outcome === "completed" ? ending.outputs : {},
      usage: noUsage,
    },
    provider_contact: "none",
    problem: ending.outcome === "failed" ? ending.problem : null,
    started_at: protocolTimestamp(conclusion.startedAt),
    finished_at: protocolTimestamp(conclusion.finishedAt ?? new Date()),
  };
}

function endingOf({ turn, outcome, startMessageId }: ToolTurnConclusion): Ending {
  const failed = (problem: Problem): Ending => ({ outcome: "failed", problem });
  if (outcome === null) return failed(createProblem("internal_error", "The connector failed while running the tool.", startMessageId));
  switch (outcome.kind) {
    case "completed":
      return completedEnding(turn, outcome.outputs, startMessageId);
    case "stopped":
      return { outcome: "cancelled" };
    case "timed_out":
      return failed(createProblem("tool_timed_out", "The tool ran past its time limit and was stopped.", startMessageId));
    case "output_too_large":
      return failed(
        createProblem("tool_output_too_large", "The tool wrote more than its output limit.", startMessageId, {
          limit: outcome.limit,
          maximum_bytes: outcome.maximumBytes,
        }),
      );
    case "failed":
      if (outcome.reason === "runtime_unavailable") {
        return failed(createProblem("tool_runtime_unavailable", "This PC does not offer the tool's runtime.", startMessageId));
      }
      return failed(
        createProblem("tool_failed", "The tool did not finish with a valid result.", startMessageId, {
          reason: outcome.reason,
          exit_code: outcome.exitCode,
        }),
      );
  }
}

function completedEnding(turn: ToolTurnStart, outputs: Readonly<Record<string, JsonValue>>, startMessageId: string): Ending {
  const declared = Object.entries(turn.tool.outputs).flatMap(([name, declaration]) => (declaration === undefined ? [] : [{ name, kind: declaration.kind }]));
  const returnedNames = Object.keys(outputs).sort();
  const declaredNames = declared.map((output) => output.name).sort();
  if (returnedNames.join("\n") !== declaredNames.join("\n")) {
    return {
      outcome: "failed",
      problem: createProblem("tool_failed", "The tool's outputs are not exactly its declared outputs.", startMessageId, {
        reason: "outputs_not_declared",
        declared: declaredNames,
        returned: returnedNames,
      }),
    };
  }
  const values = Object.fromEntries(
    declared.map(({ name, kind }) => {
      const value = outputs[name] ?? null;
      return [name, { kind, value, digest: turnInputDigest(value) } satisfies ToolValue];
    }),
  );
  return { outcome: "completed", outputs: values };
}

/**
 * The result of a tool turn that was accepted but not finished when the connector
 * stopped (CN-12). Its process died with the connector; nothing of it is kept. A tool
 * that calls no model never contacted a provider.
 */
export function interruptedToolTurnResult(record: ToolJournalTurnRecord, now: Date = new Date()): ToolTurnFinished {
  return {
    turn_id: record.turn_id,
    attempt: record.attempt,
    outcome: "failed",
    tool_run: { runtime: record.runtime, run_digest: record.run_digest, memoized: false, outputs: {}, usage: noUsage },
    provider_contact: record.provider_contact,
    problem: createProblem("turn_interrupted", "The connector stopped during the tool run.", record.start_message_id),
    started_at: record.accepted_at,
    finished_at: protocolTimestamp(now),
  };
}
