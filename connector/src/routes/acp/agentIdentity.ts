import type { TurnFinished } from "../../protocol/messages.js";
import { releaseVersionOf } from "../../protocol/identifiers.js";

/** What an agent says of itself: its `initialize` answer's name and version, and the model its session names. */
export interface ReportedAgentIdentity {
  readonly name: string | null | undefined;
  readonly version: string | null | undefined;
  readonly modelId: string | null;
}

/** The agent identity a Run is told, and what the agent said that it is not told, for the PC's log. */
export interface CheckedAgentIdentity {
  readonly identity: TurnFinished["agent"];
  readonly unchecked: Partial<Record<"name" | "version" | "model_id", string>>;
}

/** A program name as npm and adapters write one: `codex-acp`, `@zed-industries/claude-code-acp`. */
const programName = /^(?:@[a-z0-9][a-z0-9._-]{0,99}\/)?[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
/**
 * A model ID as agents name one (`gpt-5.1-codex/high`, `claude-opus-4-5[1m]`): no spaces,
 * quotes or backslashes. Not "one the agent offers": an agent may confirm an alias under an
 * ID of its own (R2-3).
 */
const modelIdShape = /^[A-Za-z0-9][A-Za-z0-9._:/@[\]+-]{0,199}$/;

/**
 * The agent's own text reaches a Run only as checked identity (D-4): a name that is a
 * program name, else the agent's ID on this PC; a release version, else `null`; a model ID
 * of a model ID's shape, else `null`. One check for every place a Run is told it.
 */
export function checkedAgentIdentity(reported: ReportedAgentIdentity, agentId: string): CheckedAgentIdentity {
  const name = reported.name != null && programName.test(reported.name) ? reported.name : null;
  const version = releaseVersionOf(reported.version);
  const modelId = reported.modelId !== null && modelIdShape.test(reported.modelId) ? reported.modelId : null;
  return {
    identity: { name: name ?? agentId, version, model_id: modelId },
    unchecked: {
      ...(reported.name != null && name === null ? { name: reported.name } : {}),
      ...(reported.version != null && version === null ? { version: reported.version } : {}),
      ...(reported.modelId !== null && modelId === null ? { model_id: reported.modelId } : {}),
    },
  };
}
