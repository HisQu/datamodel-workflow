import type { ToolJournalTurnRecord } from "../journal/journalTypes.js";
import { turnInputDigest } from "../protocol/canonicalJson.js";
import { protocolTimestamp } from "../protocol/identifiers.js";
import type { Problem, ToolRuntimeIdentity, ToolRunUsage, ToolTurnFinished, ToolTurnStart, ToolValue } from "../protocol/messages.js";
import { createProblem } from "../protocol/problems.js";
import type { JsonValue, ToolRunResult } from "../tools/toolRunTypes.js";

const noUsage: ToolRunUsage = {
  records: [],
  total: { input_tokens: null, output_tokens: null, cached_input_tokens: null, reasoning_tokens: null, cost: null },
};

export interface ToolTurnConclusion {
  readonly turn: ToolTurnStart;
  /** `null` when the connector itself failed around the run. */
  readonly result: ToolRunResult | null;
  /** The runtime without a tool, for a run that got no further. */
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
 * fails the turn. A tool contacts no provider: it uses no model, or an embedding model it
 * loads from the model folder (vector-search.md V-4). A run the connector stopped (a
 * cancel, or the connector stopping) is `cancelled`. The report names the runtime that
 * ran the tool (with a Python tool's environment and an embedding tool's model) and the
 * SHA-256 of every workspace file it read.
 */
export function toolTurnFinished(conclusion: ToolTurnConclusion): ToolTurnFinished {
  const ending = endingOf(conclusion);
  return {
    turn_id: conclusion.turn.turn_id,
    attempt: conclusion.turn.attempt,
    outcome: ending.outcome,
    tool_run: {
      runtime: withModel(conclusion.result?.runtime ?? conclusion.runtime, conclusion.turn),
      run_digest: conclusion.turn.tool.run_digest,
      memoized: false,
      outputs: ending.outcome === "completed" ? ending.outputs : {},
      usage: noUsage,
      input_files: { ...(conclusion.result?.inputFiles ?? {}) },
    },
    provider_contact: "none",
    problem: ending.outcome === "failed" ? ending.problem : null,
    started_at: protocolTimestamp(conclusion.startedAt),
    finished_at: protocolTimestamp(conclusion.finishedAt ?? new Date()),
  };
}

/** The runtime identity with the turn's embedding model, if it names one. */
export function withModel(runtime: ToolRuntimeIdentity, turn: ToolTurnStart): ToolRuntimeIdentity {
  const model = turn.tool.model ?? null;
  return model === null ? runtime : { ...runtime, model };
}

function endingOf({ turn, result, startMessageId }: ToolTurnConclusion): Ending {
  const failed = (problem: Problem): Ending => ({ outcome: "failed", problem });
  if (result === null) return failed(createProblem("internal_error", "The connector failed while running the tool.", startMessageId));
  const outcome = result.outcome;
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
      if (outcome.reason === "environment_failed") {
        return failed(createProblem("tool_environment_failed", outcome.detail ?? "The tool's environment could not be installed on this PC; the connector's log says why.", startMessageId));
      }
      if (outcome.reason === "model_unavailable") {
        return failed(createProblem("tool_model_unavailable", outcome.detail ?? "The embedding model the tool needs isn't on this PC yet.", startMessageId));
      }
      if (outcome.reason === "input_unavailable") {
        return failed(createProblem("tool_input_unavailable", outcome.detail ?? "A workspace file the tool needs is not available.", startMessageId));
      }
      if (outcome.reason === "upload_failed") {
        return failed(createProblem("tool_output_upload_failed", outcome.detail ?? "An output could not be uploaded.", startMessageId));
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
    tool_run: { runtime: record.runtime, run_digest: record.run_digest, memoized: false, outputs: {}, usage: noUsage, input_files: {} },
    provider_contact: record.provider_contact,
    problem: createProblem("turn_interrupted", "The connector stopped during the tool run.", record.start_message_id),
    started_at: record.accepted_at,
    finished_at: protocolTimestamp(now),
  };
}
