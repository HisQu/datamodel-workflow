import { programLineOf } from "../agentPrograms/agentPrograms.js";
import type { AgentPageEntry } from "../approvalPage/agentControl.js";
import type { HubConnectionState } from "../hubClient/connectionStates.js";
import type { PairingEndReason } from "../identity/pairingRecord.js";
import { connectorLanguageOf } from "../locales/language.js";
import trayTexts from "../locales/tray.json" with { type: "json" };

/**
 * How the running connector is, in one word the tray turns into a colour (F50, plan CI-4.4):
 * - `starting`: connecting to the server;
 * - `ready`: connected, with an agent ready;
 * - `needs_you`: connected, but waiting for the person on this PC (no agent ready);
 * - `error`: the server can't be reached or refused this PC.
 */
export type StatusLevel = "starting" | "ready" | "needs_you" | "error";

/** A short label for a menu and the detail beside it; the connector words both, the tray only shows them. */
export interface StatusSummary {
  readonly level: StatusLevel;
  readonly label: string;
  readonly detail: string | null;
  readonly action?: "pair_again";
}

/** An agent as the tray lists it: the PC's own page's entry, without what only the page needs, and its program's line in English. */
export type StatusAgent = Pick<
  AgentPageEntry,
  "agent_id" | "title" | "state" | "version" | "install_url" | "compatibility" | "compatibility_detail" | "program_path" | "ownership" | "adapter"
> & { readonly program_line: string | null };

/** The connector's status for the tray (`run --tray`), never a secret and never a path to a key. */
export interface ConnectorStatus {
  readonly format: "dmw-connector-status/1";
  readonly summary: StatusSummary;
  readonly server: string | null;
  readonly connector_id: string | null;
  readonly turns_running: number;
  readonly approvals_waiting: number;
  readonly agents: readonly StatusAgent[];
  readonly log_folder: string;
}

export interface RunningFacts {
  readonly server: string;
  readonly connectorId: string;
  readonly hub: HubConnectionState;
  readonly turnsRunning: number;
  readonly approvalsWaiting: number;
  /** The server welcomed this connector without `tool_runs/2`: it is older (design A-22). */
  readonly toolRunsOff: boolean;
  readonly agents: readonly AgentPageEntry[];
  readonly logFolder: string;
}

/** The status of a connector that runs. Pure: the one place that decides the summary. */
export function runningStatus(facts: RunningFacts): ConnectorStatus {
  const agents = facts.agents.filter((agent) => agent.state !== "off").map(statusAgent);
  return {
    format: "dmw-connector-status/1",
    summary: summaryOf(facts, agents),
    server: facts.server,
    connector_id: facts.connectorId,
    turns_running: facts.turnsRunning,
    approvals_waiting: facts.approvalsWaiting,
    agents,
    log_folder: facts.logFolder,
  };
}

/** The status of a connector that could not start, such as one not paired yet; `run` ends after it. */
export function stoppedStatus(summary: StatusSummary, logFolder: string, server: string | null = null): ConnectorStatus {
  return { format: "dmw-connector-status/1", summary, server, connector_id: null, turns_running: 0, approvals_waiting: 0, agents: [], log_folder: logFolder };
}

/**
 * The status of a connector that is ending (E1): what it waits for, and for how long at most;
 * past that it ends them itself (`boundedEnd`).
 */
export function stoppingStatus(facts: { readonly server: string; readonly turnsRunning: number; readonly programsRunning: number; readonly withinSeconds: number; readonly logFolder: string }): ConnectorStatus {
  const waits = [
    ...(facts.turnsRunning > 0 ? [facts.turnsRunning === 1 ? "1 running turn" : `${String(facts.turnsRunning)} running turns`] : []),
    ...(facts.programsRunning > 0 ? [facts.programsRunning === 1 ? "1 program it started" : `${String(facts.programsRunning)} programs it started`] : []),
  ];
  const detail = waits.length === 0 ? null : `Waiting for ${waits.join(" and ")} to end, at most ${String(facts.withinSeconds)} s.`;
  return { ...stoppedStatus({ level: "starting", label: "Stopping…", detail }, facts.logFolder, facts.server), turns_running: facts.turnsRunning };
}

/** A refused pairing needs the person, both at the stop and after the tray starts again. */
export function pairingProblemSummary(reason: PairingEndReason | null): StatusSummary | null {
  if (reason === null) return null;
  const words = trayTexts[connectorLanguageOf(new Intl.DateTimeFormat().resolvedOptions().locale)];
  return { level: "needs_you", label: reason === "revoked" ? words.revoked : words.serverForgotPc, detail: null, action: "pair_again" };
}

function summaryOf(facts: RunningFacts, agents: readonly StatusAgent[]): StatusSummary {
  const host = hostOf(facts.server);
  switch (facts.hub) {
    case "idle":
    case "connecting":
    case "authenticating":
    case "greeting":
      return { level: "starting", label: `Connecting to ${host}…`, detail: null };
    case "backing_off":
      return { level: "error", label: `Can't reach ${host}`, detail: "The connector tries again by itself." };
    case "stopped":
      return { level: "error", label: `Disconnected from ${host}`, detail: null };
    case "ready":
      break;
  }
  // A waiting tool approval is answered in the web app's Run, never on this PC (Johannes, 3 Nov 18:47).
  if (!agents.some((agent) => agent.state === "ready" && agent.compatibility !== "incompatible")) {
    const line = agents.find((agent) => agent.program_line !== null)?.program_line ?? agents.find((agent) => agent.compatibility === "incompatible")?.compatibility_detail ?? null;
    return { level: "needs_you", label: "No agent is ready on this PC", detail: line ?? "Set up an agent: install it, then sign in on this PC's page." };
  }
  // An older server's own refusal of tool turns names the wrong remedy; this names the right one (design A-22).
  const toolRunsOff = facts.toolRunsOff ? `Tool runs are off: ${host} is older than this connector and needs an update.` : null;
  if (facts.turnsRunning > 0) return { level: "ready", label: facts.turnsRunning === 1 ? "Working on a turn" : `Working on ${String(facts.turnsRunning)} turns`, detail: toolRunsOff ?? `Connected to ${host}` };
  return { level: "ready", label: `Connected to ${host}`, detail: toolRunsOff };
}

function statusAgent(agent: AgentPageEntry): StatusAgent {
  const { agent_id, title, state, version, install_url, compatibility, compatibility_detail, program_path, ownership, adapter } = agent;
  const program_line = programLineOf(agent.program_missing, install_url);
  return { agent_id, title, state, version, program_line, install_url, compatibility, compatibility_detail, program_path, ownership, adapter };
}

function hostOf(origin: string): string {
  return URL.canParse(origin) ? new URL(origin).host : origin;
}
