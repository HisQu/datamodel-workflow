import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import { isOnServerOrigin, type ServerOrigin } from "../config/serverOrigin.js";
import { turnInputDigest } from "../protocol/canonicalJson.js";
import { isToolRunStart, type AgentSetupKind, type PendingToolApproval, type TurnStart, type TurnStartPayload } from "../protocol/messages.js";
import type { ConnectorProblemCode } from "../protocol/problems.js";
import { effectiveAgentSetup } from "../routes/acp/adapterLaunch.js";
import type { LiveSessionSummary, SessionDirectory } from "../routes/sessionDirectory.js";

export type TurnAdmission =
  | { readonly kind: "accept" }
  | {
      readonly kind: "reject";
      readonly code: ConnectorProblemCode;
      readonly detail: string;
      readonly retriable: boolean;
      /** With `tool_consent_required`: the request the turn waits on, for the Thread to show (TA-6). */
      readonly pendingApproval?: PendingToolApproval;
    };

export interface AdmissionContext {
  readonly configuration: ConnectorConfiguration;
  /** The paired server: every URL a turn names must be on it. */
  readonly serverOrigin: ServerOrigin;
  readonly sessions: SessionDirectory;
  /** Whether a turn asking for `setup` can run on the agent now: the login that setup uses decides (TA-5b). */
  readonly agentIsReady: (agentId: string, setup: AgentSetupKind | undefined) => boolean;
  /** A turn that needs an agent slot can have one now: one is free, or an idle session gives way (CN-14). */
  readonly agentSlotAvailable: boolean;
}

const accept: TurnAdmission = { kind: "accept" };

function reject(code: ConnectorProblemCode, detail: string, retriable = false): TurnAdmission {
  return { kind: "reject", code, detail, retriable };
}

/**
 * The checks before a turn is accepted (connector.md CN-5 step 1, threads.md T-5). A
 * rejected turn contacted nothing. `retriable` for a busy connector and for a tool version
 * that waits for its owner's approval (TR-B1-01): the same turn may come again unchanged as
 * the next attempt.
 */
export function admitTurn(turn: TurnStart, context: AdmissionContext): TurnAdmission {
  const { configuration } = context;
  if (turnInputDigest(turn.input) !== turn.input_digest) {
    return reject("turn_input_digest_mismatch", "The turn's input does not match its digest.");
  }
  const profile = configuration.permission_profiles[turn.permission_profile];
  if (profile === undefined) return reject("permission_profile_unknown", "No permission profile of that name on this PC.");

  if (turn.route.kind === "agent") {
    if (configuration.agents[turn.route.agent_id] === undefined) return reject("agent_unavailable", "No agent of that name on this PC.");
    if (!context.agentIsReady(turn.route.agent_id, turn.agent_setup)) return reject("agent_unavailable", "The agent is not ready on this PC.");
  } else {
    const route = configuration.api_routes[turn.route.route_id];
    if (route === undefined) return reject("agent_unavailable", "No API route of that name on this PC.");
    if (route.models.length > 0 && !route.models.includes(turn.route.model_id)) {
      return reject("model_unavailable", "The API route does not offer the requested model.");
    }
    // Its tool loop offers DMW's MCP tools only (CN-6): a skill server would never be reached.
    if (turn.tools.skill_servers.length > 0) {
      return reject("skill_server_unavailable", "An API-key route uses DMW's tools only; skill servers need an agent route.");
    }
  }

  for (const skillServer of turn.tools.skill_servers) {
    if (configuration.skill_servers[skillServer] === undefined || !profile.skill_servers.includes(skillServer)) {
      return reject("skill_server_unavailable", "A skill server of the turn is missing or not allowed by the profile.");
    }
  }

  const live = context.sessions.find(turn.agent_session.key);
  if (turn.agent_session.mode === "continue") {
    const routeId = turn.route.kind === "agent" ? turn.route.agent_id : turn.route.route_id;
    const sameSettings =
      live !== undefined &&
      live.routeKind === turn.route.kind &&
      live.routeId === routeId &&
      live.profileName === turn.permission_profile &&
      sameAgentSetup(live, turn, configuration) &&
      sameNames(live.skillServers, turn.tools.skill_servers);
    // Not retriable: the input must change, so the server requests a new, fresh turn (T-5).
    if (!sameSettings) return reject("agent_session_unavailable", "This PC no longer has that agent session.");
    if (live.busy) return reject("connector_busy", "The agent session is running another turn.", true);
  } else {
    if (turn.mcp === null) return reject("protocol_message_invalid", "A new session needs MCP access.");
    if (!isOnServerOrigin(turn.mcp.url, context.serverOrigin)) {
      return reject("protocol_message_invalid", "The turn's MCP endpoint is not on the paired server's origin.");
    }
    if (live !== undefined) return reject("protocol_message_invalid", "That session key is already live.");
  }

  if (takesAgentSlot(turn) && !context.agentSlotAvailable) return reject("connector_busy", "No free agent slot.", true);
  return accept;
}

/**
 * A turn that takes an agent slot when accepted (connector.md CN-14): one that opens an agent
 * session (every mode but `continue`), and an API-key turn while it runs. A `continue` agent
 * turn runs in its session's slot; a tool run takes none.
 */
export function takesAgentSlot(turn: TurnStartPayload): turn is TurnStart {
  return !isToolRunStart(turn) && (turn.route.kind === "api_key" || turn.agent_session.mode !== "continue");
}

/** An agent session keeps the setup it opened with (agent-profiles.md AP-6). */
function sameAgentSetup(live: LiveSessionSummary, turn: TurnStart, configuration: ConnectorConfiguration): boolean {
  if (live.agentSetup === undefined || turn.route.kind !== "agent") return true;
  const agent = configuration.agents[turn.route.agent_id];
  return agent !== undefined && live.agentSetup === effectiveAgentSetup(agent, turn.agent_setup);
}

function sameNames(left: readonly string[], right: readonly string[]): boolean {
  return left.length === right.length && [...left].sort().every((name, index) => name === [...right].sort()[index]);
}
