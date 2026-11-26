import type { AgentProgramCheck } from "../../agentPrograms/agentPrograms.js";
import type { AgentReport, TurnFinished } from "../../protocol/messages.js";
import { releaseVersionOf } from "../../protocol/identifiers.js";

/** What an agent says of itself: its `initialize` answer's name and version, and the model its session names. */
export interface ReportedAgentIdentity {
  readonly name: string | null | undefined;
  readonly version: string | null | undefined;
  readonly modelId: string | null;
  /** The session's reasoning effort as the agent states it; `null` where it offers none. */
  readonly reasoningEffort?: string | null;
}

/** The agent identity a Run is told, and what the agent said that it is not told, for the PC's log. */
export interface CheckedAgentIdentity {
  readonly identity: TurnFinished["agent"];
  readonly unchecked: Partial<Record<"name" | "version" | "model_id" | "reasoning_effort", string>>;
}

type AgentInfo = NonNullable<AgentReport["agent_info"]>;
type AgentProgramReport = NonNullable<AgentReport["program"]>;

/** A program name as npm and adapters write one: `codex-acp`, `@zed-industries/claude-code-acp`. */
const programName = /^(?:@[a-z0-9][a-z0-9._-]{0,99}\/)?[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
/**
 * A model ID as agents name one (`gpt-5.1-codex/high`, `claude-opus-4-5[1m]`): no spaces,
 * quotes or backslashes. Not "one the agent offers": an agent may confirm an alias under an
 * ID of its own (R2-3).
 */
const modelIdShape = /^[A-Za-z0-9][A-Za-z0-9._:/@[\]+-]{0,199}$/;

/** An agent's display title as adapters give one (`Claude Code`): letters, digits, spaces, light punctuation. */
const displayTitle = /^[\p{L}\p{N}][\p{L}\p{N} ._()-]{0,63}$/u;

export function isModelIdShaped(modelId: string): boolean {
  return modelIdShape.test(modelId);
}

/** The agent's `initialize` identity as the capability report names it: the same checks; the raw values stay on the PC. */
export function reportedAgentInfo(info: AgentInfo, agentId: string): AgentInfo {
  const { identity } = checkedAgentIdentity({ name: info.name, version: info.version, modelId: null }, agentId);
  return { name: identity.name, title: info.title !== null && displayTitle.test(info.title) ? info.title : null, version: identity.version };
}

/**
 * The agent's program as the report and a failed session name it (ADR-0046 D-5): which one
 * runs and the one this release was tested with, versions as release versions only, never a
 * path. `null` for an agent without a known program.
 */
export function reportedProgram(check: AgentProgramCheck | null): AgentProgramReport | null {
  if (check === null) return null;
  return {
    choice: check.choice,
    version: check.kind === "found" ? releaseVersionOf(check.version) : null,
    tested_version: releaseVersionOf(check.bundled?.version),
    tested_present: check.bundled?.present === true,
  };
}

/**
 * The agent's own text reaches a Run only as checked identity (D-4): a name that is a
 * program name, else the agent's ID on this PC; a release version, else `null`; a model ID
 * of a model ID's shape, else `null`. One check for every place a Run is told it.
 */
export function checkedAgentIdentity(reported: ReportedAgentIdentity, agentId: string): CheckedAgentIdentity {
  const name = reported.name != null && programName.test(reported.name) ? reported.name : null;
  const version = releaseVersionOf(reported.version);
  const modelId = reported.modelId !== null && isModelIdShaped(reported.modelId) ? reported.modelId : null;
  const effort = reported.reasoningEffort ?? null;
  const reasoningEffort = effort !== null && isModelIdShaped(effort) ? effort : null;
  return {
    identity: { name: name ?? agentId, version, model_id: modelId, ...(reasoningEffort === null ? {} : { reasoning_effort: reasoningEffort }) },
    unchecked: {
      ...(reported.name != null && name === null ? { name: reported.name } : {}),
      ...(reported.version != null && version === null ? { version: reported.version } : {}),
      ...(reported.modelId !== null && modelId === null ? { model_id: reported.modelId } : {}),
      ...(effort !== null && reasoningEffort === null ? { reasoning_effort: effort } : {}),
    },
  };
}
