import type { PermissionOption, RequestPermissionOutcome, RequestPermissionRequest, ToolCallUpdate } from "@agentclientprotocol/sdk";

import type { PermissionProfileConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { WorkspaceBoundary } from "../../workspaces/workspaceBoundary.js";

export type PermissionDecision = "allow" | "deny";

/** The Run's box (threads.md T-3c): read and edited under every profile, but its read-only folders. */
export interface BoxAccess {
  readonly folder: WorkspaceBoundary;
  /** `inputs/` and the skills: read, never changed. */
  readonly readOnly: readonly WorkspaceBoundary[];
}

/** What the profile allows for one turn: the box, its settings and workspace, the MCP servers it may call. */
export interface PermissionContext {
  readonly profile: PermissionProfileConfiguration;
  readonly box: BoxAccess;
  /** The profile's own workspace, opened beside the box; `null` for the box only. */
  readonly workspace: WorkspaceBoundary | null;
  /** `dmw` and the skill servers allowed for this turn. */
  readonly allowedMcpServers: ReadonlySet<string>;
  /** The agent's commands run in its harness's OS sandbox, confined to the box (the agent's `command_sandbox`). */
  readonly commandsSandboxed: boolean;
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
const agentConfigurationFolders = new Set([".claude", ".codex", ".gemini", ".agents"]);
const agentConfigurationFiles = new Set([".mcp.json"]);

function isAgentConfiguration(root: WorkspaceBoundary, location: string): boolean {
  const segments = root.reportableLocation(location).toLowerCase().split("/");
  return segments.some((segment) => agentConfigurationFolders.has(segment)) || agentConfigurationFiles.has(segments.at(-1) ?? "");
}

/**
 * The profile's answer to one `session/request_permission` (connector.md CN-8, threads.md
 * T-3c). Every read and write kind names at least one location, and each must be allowed:
 * inside the box under every profile (written only outside its read-only folders), or inside
 * the profile's workspace as its `read` and `write` settings allow; never in the agents' own
 * configuration (security review M-8). Programs run as `execute` says: `sandboxed` only where
 * the harness's sandbox confines them to the box. An MCP tool approval is answered by the
 * server the tool belongs to: allowed for `dmw` and the turn's skill servers, denied
 * otherwise, whatever kind the agent gives it.
 */
export function decidePermission(toolCall: ToolCallUpdate, context: PermissionContext, mcpToolApproval = false): PermissionDecision {
  if (mcpToolApproval) {
    const server = mcpServerOfToolCall(toolCall);
    return server !== null && context.allowedMcpServers.has(server) ? "allow" : "deny";
  }
  const locations = (toolCall.locations ?? []).map((location) => location.path);
  const kind = toolCall.kind ?? "other";
  switch (kind) {
    case "read":
    case "search":
      return locations.length > 0 && locations.every((location) => readable(location, context)) ? "allow" : "deny";
    case "edit":
    case "delete":
    case "move":
      return locations.length > 0 && locations.every((location) => writable(location, context)) ? "allow" : "deny";
    case "execute":
      return context.profile.execute === "sandboxed" ? (context.commandsSandboxed ? "allow" : "deny") : context.profile.execute;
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

function readable(location: string, { box, workspace, profile }: PermissionContext): boolean {
  return box.folder.contains(location) || (profile.read === "allow" && workspace !== null && workspace.contains(location));
}

function writable(location: string, { box, workspace, profile }: PermissionContext): boolean {
  if (box.folder.contains(location)) return !box.readOnly.some((part) => part.contains(location)) && !isAgentConfiguration(box.folder, location);
  return profile.write === "allow" && workspace !== null && workspace.contains(location) && !isAgentConfiguration(workspace, location);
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
