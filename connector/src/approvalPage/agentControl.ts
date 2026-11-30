import type { ProgramMissing } from "../agentPrograms/agentPrograms.js";
import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { AgentSignInStart, AgentSignOutRequest, AgentSignOutStart } from "../protocol/messages.js";
import type { PermissionMode } from "../routes/acp/acpSessionOpener.js";

/**
 * Claude Code's or Codex's program as the page offers it (Johannes, 27 Oct): the bundled one
 * or the person's own install, side by side. A packaged connector downloads the bundled one
 * once it is chosen, at setup or here, with its size shown beside it; one nobody chose yet
 * downloads on Download.
 */
export interface AgentProgramChoiceEntry {
  readonly choice: "bundled" | "own";
  /** `null` when DMW bundles none for this system. */
  readonly bundled: {
    readonly version: string;
    readonly present: boolean;
    /** Whether this connector downloads it (a packaged one); from source it comes with the packages. */
    readonly downloadable: boolean;
    /** The download's size once the registry told it. */
    readonly size_bytes: number | null;
    readonly download: "idle" | "downloading" | "failed";
    readonly received_bytes: number;
    /** Why the last download failed. */
    readonly problem: string | null;
  } | null;
  /** The person's own install, where the connector found one. */
  readonly own: { readonly path: string; readonly version: string | null } | null;
}

/** An agent as the PC's own page shows it (F49): off, or its reported status. */
export interface AgentPageEntry {
  readonly agent_id: string;
  /** What the agent calls itself once it answered; `null` before. */
  readonly title: string | null;
  readonly state: "off" | "ready" | "not_installed" | "not_logged_in" | "failed";
  /** Why it is not ready, as the connector reports it. */
  readonly detail: string | null;
  /** Its login is open in the browser. */
  readonly signing_in: boolean;
  /** How to sign it in where DMW can't, as configured. */
  readonly hint: string | null;
  /** The agent program's version, as it printed it (O-3); `null` when unknown. */
  readonly version: string | null;
  /** Why its program is missing, which the page says in its language, and its install page (O-3). */
  readonly program_missing: ProgramMissing | null;
  readonly install_url: string | null;
  /** Whether it can run DMW turns, as discovered (provider-updates report §4); `null` when not installed or off. */
  readonly compatibility: "compatible" | "incompatible" | "unknown" | null;
  readonly compatibility_detail: string | null;
  /** The executable that runs: its real path, and who updates it; `null` when none was found. */
  readonly program_path: string | null;
  readonly ownership: "user" | "managed" | null;
  /** The ACP adapter, as `package version`. */
  readonly adapter: string | null;
  /** Its program choice; `null` for an agent without one, such as OpenCode or one that is off. */
  readonly program: AgentProgramChoiceEntry | null;
  /**
   * Tool approval (connector.md TA-3): the agent's own permission modes, as its sessions
   * offered them, the one chosen here (`null`: the mode it opens with), and its mode that
   * never asks, whose own description the page shows beside it as its warning. `null` for an
   * agent that is off or has offered none yet.
   */
  readonly permission: { readonly chosen: string | null; readonly modes: readonly PermissionMode[]; readonly never_asks: string | null } | null;
}

/**
 * What the page may do with the PC's agents (F49): sign one in, through its own login, and
 * turn one on or off. Only the PC owner, signed in to this page, does this. The server may
 * ask to start a sign-in, when the person asks in the web app (F122); only the person at
 * this PC completes it, in the agent's own login, and no credential reaches the server.
 */
export interface AgentControl {
  entries(): readonly AgentPageEntry[];
  /** Starts the agent's login in the background, for the page or the server's request. */
  signIn(agentId: string): AgentSignInStart;
  /** Starts the agent's own sign-out in the background, for the server's request (IM-CONNECTORS); `change_account` then signs it in. */
  signOut(request: AgentSignOutRequest): AgentSignOutStart;
  /** Writes the change to connector.toml; whether that agent exists. */
  setEnabled(agentId: string, enabled: boolean): boolean;
  /** "Check again" (O-3): looks for every agent's program again and probes it, in the background. */
  checkAgain(): void;
  /** Writes the agent's program choice to connector.toml; whether that agent has the choice. */
  setProgram(agentId: string, program: "bundled" | "own"): boolean;
  /** Points the agent at the program the PC owner chose, or finds it again with `null`; whether it was taken. */
  setProgramPath(agentId: string, programPath: string | null): boolean;
  /** Starts downloading the agent's bundled program, as the PC owner asked; whether it started. */
  downloadProgram(agentId: string): boolean;
  /** Writes the agent's permission mode to connector.toml; whether the agent offers that mode. */
  setPermissionMode(agentId: string, mode: string): boolean;
  /** How many agents may run on this PC at once (connector.md CN-14). */
  agentsAtOnce(): AgentsAtOnce;
  /** Writes it to connector.toml and applies it at once; whether it could be written. */
  setAgentsAtOnce(value: AgentsAtOnce): boolean;
}

/** The PC owner's setting: a number of agents, or no limit (Johannes, 30 Oct). */
export type AgentsAtOnce = ConnectorConfiguration["limits"]["agents_at_once"];

export type AgentPageAction =
  | { readonly kind: "agents_check" }
  | { readonly kind: "agent_sign_in"; readonly agent_id: string }
  | { readonly kind: "agent_enabled"; readonly agent_id: string; readonly enabled: boolean }
  | { readonly kind: "agent_program"; readonly agent_id: string; readonly program: "bundled" | "own" }
  | { readonly kind: "agent_program_path"; readonly agent_id: string; readonly path: string | null }
  | { readonly kind: "agent_download"; readonly agent_id: string }
  | { readonly kind: "agent_permission_mode"; readonly agent_id: string; readonly mode: string }
  | { readonly kind: "agents_at_once"; readonly value: AgentsAtOnce };

/** Parses a write to the agent part of the page; `null` if it is not one. */
export function agentPageActionOf(path: string, body: unknown): AgentPageAction | null {
  if (body === null || typeof body !== "object") return null;
  if (path === "/api/agents/check") return { kind: "agents_check" };
  const fields = body as Record<string, unknown>;
  const atOnce = fields["agents_at_once"];
  if (path === "/api/agents/at-once") {
    return atOnce === "unlimited" || (typeof atOnce === "number" && Number.isSafeInteger(atOnce) && atOnce >= 1) ? { kind: "agents_at_once", value: atOnce } : null;
  }
  const agentId = fields["agent_id"];
  if (typeof agentId !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(agentId)) return null;
  if (path === "/api/agents/sign-in") return { kind: "agent_sign_in", agent_id: agentId };
  if (path === "/api/agents/enabled" && typeof fields["enabled"] === "boolean") return { kind: "agent_enabled", agent_id: agentId, enabled: fields["enabled"] };
  const program = fields["program"];
  if (path === "/api/agents/program" && (program === "bundled" || program === "own")) return { kind: "agent_program", agent_id: agentId, program };
  // "Choose the program…": the path as the owner gave it; an empty one finds the program again.
  const programPath = fields["path"];
  if (path === "/api/agents/program-path" && typeof programPath === "string" && programPath.length <= 4096) {
    return { kind: "agent_program_path", agent_id: agentId, path: programPath.trim() === "" ? null : programPath };
  }
  if (path === "/api/agents/download") return { kind: "agent_download", agent_id: agentId };
  const mode = fields["mode"];
  if (path === "/api/agents/permission-mode" && typeof mode === "string" && mode.length > 0 && mode.length <= 200) return { kind: "agent_permission_mode", agent_id: agentId, mode };
  return null;
}

export function applyAgentPageAction(control: AgentControl, action: AgentPageAction): boolean {
  switch (action.kind) {
    case "agents_check":
      control.checkAgain();
      return true;
    case "agent_sign_in":
      return control.signIn(action.agent_id) === "started";
    case "agent_enabled":
      return control.setEnabled(action.agent_id, action.enabled);
    case "agent_program":
      return control.setProgram(action.agent_id, action.program);
    case "agent_program_path":
      return control.setProgramPath(action.agent_id, action.path);
    case "agent_download":
      return control.downloadProgram(action.agent_id);
    case "agent_permission_mode":
      return control.setPermissionMode(action.agent_id, action.mode);
    case "agents_at_once":
      return control.setAgentsAtOnce(action.value);
  }
}
