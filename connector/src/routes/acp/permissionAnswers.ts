import path from "node:path";

import type { PermissionOption, RequestPermissionOutcome, RequestPermissionRequest, ToolCallUpdate } from "@agentclientprotocol/sdk";

import type { PermissionProfileConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { WorkspaceBoundary } from "../../workspaces/workspaceBoundary.js";

export type PermissionDecision = "allow" | "deny";

/** What the profile allows for one turn: its settings, its workspace, the MCP servers it may call. */
export interface PermissionContext {
  readonly profile: PermissionProfileConfiguration;
  readonly workspace: WorkspaceBoundary;
  /** `dmw` and the skill servers allowed for this turn. */
  readonly allowedMcpServers: ReadonlySet<string>;
  /** The step's draft file (threads.md T-3b), which every profile lets the agent read and edit; `null` for a turn without one. */
  readonly draftFile: string | null;
}

/** Whether every location is the step's draft file: the connector made it, outside every workspace, and it holds only the step's output. */
function onlyTheDraft(locations: readonly string[], draftFile: string | null): boolean {
  if (draftFile === null || locations.length === 0) return false;
  const comparable = (location: string): string => {
    const resolved = path.resolve(location);
    return process.platform === "win32" || process.platform === "darwin" ? resolved.toLowerCase() : resolved;
  };
  const draft = comparable(draftFile);
  return locations.every((location) => comparable(location) === draft);
}

/**
 * Whether the adapter itself marks the request as approving an MCP tool call. Codex
 * (`@agentclientprotocol/codex-acp` 2.2) asks this way, with kind `execute`, instead of
 * through ACP elicitation (Q-54). The mark is the adapter's, not the model's text.
 */
export function isMcpToolApproval(request: Pick<RequestPermissionRequest, "_meta">): boolean {
  return request._meta?.["is_mcp_tool_approval"] === true;
}

/**
 * Folders and files in a workspace where agents keep settings that run code: hooks in
 * `.claude/settings.json`, MCP servers in `.mcp.json`, `.codex/config.toml`,
 * `.gemini/settings.json`. Writing there would turn a write permission into running
 * commands, so it is refused (security review M-8).
 */
const agentConfigurationFolders = new Set([".claude", ".codex", ".gemini"]);
const agentConfigurationFiles = new Set([".mcp.json"]);

function isAgentConfiguration(workspace: WorkspaceBoundary, location: string): boolean {
  const segments = workspace.reportableLocation(location).toLowerCase().split("/");
  return segments.some((segment) => agentConfigurationFolders.has(segment)) || agentConfigurationFiles.has(segments.at(-1) ?? "");
}

/**
 * The profile's answer to one `session/request_permission` (connector.md CN-8). Locations
 * must all lie inside the workspace for read and write kinds; each must name at least
 * one, and none in the agents' own configuration (security review M-8). The one exception
 * under every profile: reading and editing exactly the step's draft file (threads.md T-3b). An MCP tool approval is
 * answered by the server the tool belongs to: allowed for `dmw` and the turn's skill
 * servers, denied otherwise, whatever kind the agent gives it.
 */
export function decidePermission(toolCall: ToolCallUpdate, context: PermissionContext, mcpToolApproval = false): PermissionDecision {
  if (mcpToolApproval) {
    const server = mcpServerOfToolCall(toolCall);
    return server !== null && context.allowedMcpServers.has(server) ? "allow" : "deny";
  }
  const locations = (toolCall.locations ?? []).map((location) => location.path);
  const insideWorkspace = locations.length > 0 && locations.every((location) => context.workspace.contains(location));
  const kind = toolCall.kind ?? "other";
  if ((kind === "read" || kind === "search" || kind === "edit") && onlyTheDraft(locations, context.draftFile)) return "allow";
  switch (kind) {
    case "read":
    case "search":
      return context.profile.read === "allow" && insideWorkspace ? "allow" : "deny";
    case "edit":
    case "delete":
    case "move": {
      const writable = locations.length > 0 && insideWorkspace && !locations.some((location) => isAgentConfiguration(context.workspace, location));
      return context.profile.write === "allow" && writable ? "allow" : "deny";
    }
    case "execute":
      return context.profile.execute;
    case "fetch":
      return context.profile.fetch;
    case "think":
      return "allow";
    case "switch_mode":
    case "other": {
      const server = mcpServerOfToolCall(toolCall);
      return server !== null && context.allowedMcpServers.has(server) ? "allow" : "deny";
    }
  }
}

/**
 * The agent's own option for a decision, always a `once` kind, never `always`, so an
 * agent cannot remember a wider grant. `null`: no fitting option (the turn is then
 * cancelled with `permission_answer_impossible`).
 */
export function answerFor(decision: PermissionDecision, options: readonly PermissionOption[]): RequestPermissionOutcome | null {
  const wantedKind = decision === "allow" ? "allow_once" : "reject_once";
  const option = options.find((candidate) => candidate.kind === wantedKind);
  return option === undefined ? null : { outcome: "selected", optionId: option.optionId };
}

function property(value: unknown, key: string): unknown {
  return value !== null && typeof value === "object" ? (value as Record<string, unknown>)[key] : undefined;
}

const mcpToolNamePattern = /^mcp__([^_].*?)__/;
const codexMcpTitlePattern = /^MCP \S+ on (\S+)$/;
const codexMcpItemTitlePattern = /^mcp\.([^.\s]+)\.\S+$/;

/**
 * The MCP server a tool call belongs to, as the adapters report it: Claude's
 * `_meta.claudeCode.mcpServer.name` or an `mcp__<server>__<tool>` name; Codex's
 * `mcp.<server>.<tool>` title, "MCP <tool> on <server>" description or `rawInput.server`
 * (`serverName` for a standalone approval). Agent-supplied text; it only ever narrows a
 * decision to servers the profile allows anyway.
 */
export function mcpServerOfToolCall(toolCall: ToolCallUpdate): string | null {
  const claudeMeta = toolCall._meta?.["claudeCode"];
  const claudeServerName = property(property(claudeMeta, "mcpServer"), "name");
  if (typeof claudeServerName === "string") return claudeServerName;
  for (const field of ["server", "serverName"]) {
    const rawServer = property(toolCall.rawInput, field);
    if (typeof rawServer === "string" && rawServer !== "") return rawServer;
  }
  const candidates = [property(claudeMeta, "toolName"), toolCall.name, toolCall.title];
  for (const candidate of candidates) {
    if (typeof candidate !== "string") continue;
    const server =
      mcpToolNamePattern.exec(candidate)?.[1] ?? codexMcpTitlePattern.exec(candidate)?.[1] ?? codexMcpItemTitlePattern.exec(candidate)?.[1];
    if (server !== undefined) return server;
  }
  return null;
}
