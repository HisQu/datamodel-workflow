import type { EntryPayload, ThreadEntry, ToolTurnFinishedPayload, TurnUsage } from "../../../api/threads/liveMessages";

/** Fictional log entries for the log's tests: a tool step's request, outputs and result. */

export const THREAD = "0192f0c6-0000-7000-8000-00000000000a";

export function entry(number: number, payload: EntryPayload): ThreadEntry {
  return { thread_id: THREAD, number, at: "2026-10-20T09:04:00Z", author: { kind: "system" }, payload };
}

export const NO_USAGE: TurnUsage = {
  records: [],
  total: { input_tokens: null, output_tokens: null, cached_input_tokens: null, reasoning_tokens: null, cost: null },
};

/** A built-in tool step's request. */
export function toolRequested(number: number, turnId: string, stepKey = "check"): ThreadEntry {
  return entry(number, {
    kind: "tool_turn_requested",
    turn_id: turnId,
    step_key: stepKey,
    step: `${stepKey}-step@v1`,
    based_on_entry: number - 1,
    route: { kind: "built_in" },
    permission_profile: null,
    run: {
      tool: "builtin:run_checks@1",
      tool_name: "run_checks",
      model_use: "none",
      parameters: {},
      inputs: {},
      outputs: {},
      limits: null,
      run_digest: "sha256:run",
    },
    versions_used: {
      workflow: null,
      step: `${stepKey}-step@v1`,
      tool: "builtin:run_checks@1",
      content_version: "content@v1",
      corpus_version: null,
      subject: null,
      inputs: [],
      server_version: "0.1.0",
    },
    proposes: null,
    requested_by: null,
  });
}

export function checkOutput(
  number: number,
  turnId: string,
  statuses: readonly ("pass" | "fail" | "cannot_run" | "not_checked")[],
  changeSetId: string | null = "change-set-1",
): ThreadEntry {
  return entry(number, {
    kind: "step_output",
    turn_id: turnId,
    part: "report",
    output: {
      output_kind: "value",
      value_kind: "check_report",
      digest: "sha256:fictional",
      value: {
        check_run_id: "run-1",
        status: statuses.includes("fail") ? "fail" : "pass",
        change_set_id: changeSetId,
        results: statuses.map((status, index) => ({
          check_id: `check-${String(index)}`,
          kind: "consistency",
          status,
          summary: `Fictional check ${String(index)} ${status}`,
          findings: [],
          finding_count: 0,
        })),
      },
    },
  });
}

export function changeSetOutput(number: number, turnId: string): ThreadEntry {
  return entry(number, {
    kind: "step_output",
    turn_id: turnId,
    part: "proposal",
    output: { output_kind: "change_set", change_set_id: "change-set-2", head: "abc123" },
  });
}

export function toolFinished(
  number: number,
  turnId: string,
  outcome: ToolTurnFinishedPayload["outcome"] = "completed",
  outputs: readonly number[] = [],
): ThreadEntry {
  return entry(number, {
    kind: "tool_turn_finished",
    turn_id: turnId,
    request_entry: number - 1 - outputs.length,
    outcome,
    output_entries: [...outputs],
    runtime: { runtime: "built_in", version: "0.1.0", sdk_version: null, environment_digest: null },
    memoized: false,
    usage: NO_USAGE,
    provider_contact: "none",
    problem: null,
    connector_id: null,
    started_at: "2026-10-20T09:04:00.000Z",
    finished_at: "2026-10-20T09:04:00.223Z",
    reported_by: "server",
  });
}

export function message(number: number): ThreadEntry {
  return {
    ...entry(number, { kind: "message", text: "A fictional note.", mentions: [] }),
    author: { kind: "user", user_id: "0192f0c6-0000-7000-8000-0000000000b1" },
  };
}
