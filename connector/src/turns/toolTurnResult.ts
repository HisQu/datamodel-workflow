import type { ToolJournalTurnRecord } from "../journal/journalTypes.js";
import { turnInputDigest } from "../protocol/canonicalJson.js";
import { protocolTimestamp } from "../protocol/identifiers.js";
import type { Problem, ToolRunFinished, ToolRunOutput, ToolRunRuntimeIdentity, ToolRunStart, ToolRunUsage } from "../protocol/messages.js";
import { createProblem } from "../protocol/problems.js";
import type { JsonValue, RuntimeIdentity, ToolFailureReason, ToolRunResult } from "../tools/toolRunTypes.js";

const noUsage: ToolRunUsage = {
  records: [],
  total: { input_tokens: null, output_tokens: null, cached_input_tokens: null, reasoning_tokens: null, cost: null },
};

export interface ToolTurnConclusion {
  readonly turn: ToolRunStart;
  /** `null` when the connector itself failed around the run. */
  readonly result: ToolRunResult | null;
  /** The runtime without a tool, for a run that got no further. */
  readonly runtime: RuntimeIdentity;
  readonly startMessageId: string;
  readonly startedAt: Date;
  readonly finishedAt?: Date;
}

type Ending =
  | { readonly outcome: "completed"; readonly outputs: Record<string, ToolRunOutput> }
  | { readonly outcome: "cancelled" }
  | { readonly outcome: "failed"; readonly problem: Problem };

/**
 * The `turn.finished` payload of a tool run (processes.md P-6, `tool_runs/2`). Every declared
 * output, and no other, comes back as its value with its digest; its kind is the server's to
 * apply and check. A tool contacts no provider: it uses no model, or an embedding model it
 * loads from the model folder (vector-search.md V-4). A run the connector stopped (a cancel,
 * or the connector stopping) is `cancelled`. The report names the runtime that ran the tool
 * (with a Python tool's environment and an embedding tool's model), the SDK it staged by
 * version and digest, and the SHA-256 of every workspace file it read.
 */
export function toolTurnFinished(conclusion: ToolTurnConclusion): ToolRunFinished {
  const ending = endingOf(conclusion);
  return {
    turn_id: conclusion.turn.turn_id,
    attempt: conclusion.turn.attempt,
    outcome: ending.outcome,
    run_report: {
      runtime: runIdentity(conclusion.result?.runtime ?? conclusion.runtime, conclusion.turn, conclusion.result?.sdkDigest ?? null),
      run_digest: conclusion.turn.run.run_digest,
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

/** The runtime identity a run reports: the runtime's, the SDK the turn brought and, once staged, its digest, and the turn's embedding model if it names one. */
export function runIdentity(runtime: RuntimeIdentity, turn: ToolRunStart, sdkDigest: string | null): ToolRunRuntimeIdentity {
  const model = turn.run.model ?? null;
  return {
    ...runtime,
    sdk_version: turn.run.sdk.version,
    ...(sdkDigest === null ? {} : { sdk_digest: sdkDigest }),
    ...(model === null ? {} : { model }),
  };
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
        // The kind of cause picks the Run's text: only a network failure is told to check the internet.
        const setupCause = outcome.setupCause === undefined ? {} : { reason: outcome.setupCause };
        return failed(createProblem("tool_environment_failed", outcome.detail ?? "The tool's environment could not be installed on this PC; the connector's log says why.", startMessageId, setupCause));
      }
      if (outcome.reason === "model_unavailable") {
        return failed(createProblem("tool_model_unavailable", outcome.detail ?? "The embedding model the tool needs isn't on this PC yet.", startMessageId));
      }
      if (outcome.reason === "input_unavailable") {
        return failed(createProblem("tool_input_unavailable", outcome.detail ?? "An input the tool needs could not be staged on this PC.", startMessageId));
      }
      if (outcome.reason === "upload_failed") {
        return failed(createProblem("tool_output_upload_failed", outcome.detail ?? "An output could not be uploaded.", startMessageId));
      }
      return failed(
        createProblem("tool_failed", failureMessage(outcome.reason, outcome.detail, turn), startMessageId, {
          reason: outcome.reason,
          exit_code: outcome.exitCode,
        }),
      );
  }
}

/** What the step says of a tool that failed: its own refusal, or that it reached its memory limit, where known. */
function failureMessage(reason: ToolFailureReason, refusal: string | undefined, turn: ToolRunStart): string {
  if (refusal !== undefined) return `The tool stopped: ${refusal}`;
  if (reason !== "memory_exhausted") return "The tool did not finish with a valid result.";
  const megabytes = String(turn.run.limits.memory_megabytes);
  return `The tool reached its memory limit of ${megabytes} MB and was stopped. Give it less input at once, or raise the tool's memory limit in a reviewed change.`;
}

function completedEnding(turn: ToolRunStart, outputs: Readonly<Record<string, JsonValue>>, startMessageId: string): Ending {
  const declaredNames = Object.entries(turn.run.outputs).flatMap(([name, declaration]) => (declaration === undefined ? [] : [name])).sort();
  const returnedNames = Object.keys(outputs).sort();
  if (returnedNames.join("\n") !== declaredNames.join("\n")) {
    return {
      outcome: "failed",
      problem: createProblem("tool_failed", "The tool's outputs are not exactly its declared outputs.", startMessageId, {
        reason: "outputs_not_declared",
        declared: declaredNames,
        // Names the tool chose are its own words: only the declared ones it left out, and how many others it wrote.
        missing: declaredNames.filter((name) => !returnedNames.includes(name)),
        undeclared_count: returnedNames.filter((name) => !declaredNames.includes(name)).length,
      }),
    };
  }
  const values = Object.fromEntries(
    declaredNames.map((name) => {
      const value = outputs[name] ?? null;
      return [name, { value, digest: turnInputDigest(value) } satisfies ToolRunOutput];
    }),
  );
  return { outcome: "completed", outputs: values };
}

/**
 * The result of a tool run that was accepted but not finished when the connector stopped
 * (CN-12). Its process died with the connector; nothing of it is kept. A tool that calls no
 * model never contacted a provider.
 */
export function interruptedToolTurnResult(record: ToolJournalTurnRecord, now: Date = new Date()): ToolRunFinished {
  return {
    turn_id: record.turn_id,
    attempt: record.attempt,
    outcome: "failed",
    run_report: { runtime: record.runtime, run_digest: record.run_digest, memoized: false, outputs: {}, usage: noUsage, input_files: {} },
    provider_contact: record.provider_contact,
    problem: createProblem("turn_interrupted", "The connector stopped during the tool run.", record.start_message_id),
    started_at: record.accepted_at,
    finished_at: protocolTimestamp(now),
  };
}
