import type { Problem, ToolRunFinished, TurnFinished, TurnFinishedPayload } from "../protocol/messages.js";
import { releaseVersionOf } from "../protocol/identifiers.js";
import { checkedAgentIdentity } from "../routes/acp/agentIdentity.js";
import { uvVersionOf } from "../tools/python/uvProgram.js";

const reasonCode = /^[a-z][a-z0-9_]{0,63}$/;

/**
 * A result an earlier run of the connector journaled, as it is sent again (D-4). That run may
 * have been an older version, whose failures carried the agent's or another program's text.
 * Its words can't be told apart from DMW's afterwards, so it is sent with what DMW can vouch
 * for: the problem code's own title and its reason code, and checked identity. Agent answers
 * and tool-call titles are the turn's transcript and go as journaled.
 */
export function resentResultOf(result: TurnFinishedPayload): TurnFinishedPayload {
  const problem = result.problem === null ? null : vouchedProblemOf(result.problem);
  return "run_report" in result ? resentToolResultOf(result, problem) : resentAgentResultOf(result, problem);
}

function vouchedProblemOf(problem: Problem): Problem {
  const reason = problem.details["reason"];
  return { ...problem, detail: problem.title, details: typeof reason === "string" && reasonCode.test(reason) ? { reason } : {} };
}

function resentAgentResultOf(result: TurnFinished, problem: Problem | null): TurnFinished {
  const agent = checkedAgentIdentity({ name: result.agent.name, version: result.agent.version, modelId: result.agent.model_id }, "unknown").identity;
  const records = result.usage.records.map((record) => {
    const identity = checkedAgentIdentity({ name: record.agent_name, version: record.agent_version, modelId: record.model_id }, "unknown").identity;
    return { ...record, agent_name: record.agent_name === null ? null : identity.name, agent_version: identity.version, model_id: identity.model_id };
  });
  return { ...result, problem, agent: { ...result.agent, ...agent }, usage: { ...result.usage, records } };
}

function resentToolResultOf(result: ToolRunFinished, problem: Problem | null): ToolRunFinished {
  const { runtime } = result.run_report;
  const runtimeVersion = releaseVersionOf(runtime.runtime_version) ?? uvVersionOf(runtime.runtime_version);
  return { ...result, problem, run_report: { ...result.run_report, runtime: { ...runtime, runtime_version: runtimeVersion } } };
}
