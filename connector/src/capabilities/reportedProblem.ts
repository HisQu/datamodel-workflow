import type { Problem } from "../protocol/messages.js";
import { createProblem, type ConnectorProblemCode } from "../protocol/problems.js";

export interface ReportedProblem {
  readonly code: ConnectorProblemCode;
  readonly detail: string;
}

/** A report's problem names the message that carries the report. */
export function reportedProblem(problem: ReportedProblem | null, reportMessageId: string, details: Record<string, string>): Problem | null {
  return problem === null ? null : createProblem(problem.code, problem.detail, reportMessageId, details);
}
