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
  /** How to install or sign it in where DMW can't, such as OpenCode's own install. */
  readonly hint: string | null;
}

/**
 * What the page may do with the PC's agents (F49): sign one in, through its own login, and
 * turn one on or off. Only the PC owner, signed in to this page, does this; the server and
 * the web app never take part (as for tool approvals, TA-1).
 */
export interface AgentControl {
  entries(): readonly AgentPageEntry[];
  /** Starts the agent's login in the background; whether it started. */
  signIn(agentId: string): boolean;
  /** Writes the change to connector.toml; whether that agent exists. */
  setEnabled(agentId: string, enabled: boolean): boolean;
}

export type AgentPageAction =
  | { readonly kind: "agent_sign_in"; readonly agent_id: string }
  | { readonly kind: "agent_enabled"; readonly agent_id: string; readonly enabled: boolean };

/** Parses a write to the agent part of the page; `null` if it is not one. */
export function agentPageActionOf(path: string, body: unknown): AgentPageAction | null {
  if (body === null || typeof body !== "object") return null;
  const fields = body as Record<string, unknown>;
  const agentId = fields["agent_id"];
  if (typeof agentId !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(agentId)) return null;
  if (path === "/api/agents/sign-in") return { kind: "agent_sign_in", agent_id: agentId };
  if (path === "/api/agents/enabled" && typeof fields["enabled"] === "boolean") return { kind: "agent_enabled", agent_id: agentId, enabled: fields["enabled"] };
  return null;
}

export function applyAgentPageAction(control: AgentControl, action: AgentPageAction): boolean {
  return action.kind === "agent_sign_in" ? control.signIn(action.agent_id) : control.setEnabled(action.agent_id, action.enabled);
}
