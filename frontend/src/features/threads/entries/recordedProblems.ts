import type { ProblemPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import type { UiError } from "../../../errors/uiError";

type RecordedProblem = ProblemPayload["problem"];

/** Whether an entry records a problem: a `problem` entry, or a turn that ended with one. */
export function recordsProblem(entry: ThreadEntry): boolean {
  return "problem" in entry.payload && entry.payload.problem != null;
}

/**
 * A problem recorded in the log (a `problem` entry, or a failed turn's problem) as the one
 * error type, so it is worded by code like every other error (NFR-5). It is history, not a
 * failed request: it has no request to quote.
 */
export function recordedProblemError(problem: RecordedProblem): UiError {
  return {
    kind: "problem",
    problem: {
      type: `urn:dmw:error:${problem.code}`,
      title: problem.title,
      status: problem.status,
      detail: problem.detail,
      instance: "",
      code: problem.code,
      requestId: "",
      details: problem.details,
    },
  };
}

/** The tested program a failed session's Run offers its PC's owner (ADR-0046 D-5): the agent on that PC and the version its connector pins. */
export interface TestedProgramOffer {
  readonly agentId: string;
  readonly testedVersion: string;
}

/**
 * The offer where the agent's session failed while the person's own install ran and its
 * connector pins a tested version; `null` otherwise, and for connectors that predate naming
 * the agent in the failure.
 */
export function testedProgramOffer(problem: Pick<RecordedProblem, "details">): TestedProgramOffer | null {
  const { agent_id: agentId, program_choice: choice, tested_version: testedVersion } = problem.details;
  if (typeof agentId !== "string" || choice !== "own" || typeof testedVersion !== "string") return null;
  return { agentId, testedVersion };
}
