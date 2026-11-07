import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { AgentSetupKind } from "../../protocol/messages.js";
import type { SwitchedOff } from "./personalLayer/personalLayerInspector.js";

/**
 * Whether a turn lets Claude Code's own auto memory in (agent-profiles.md AP-4), which can't
 * read without saving notes: only for the person's own setup, opted in (`use_personal_memory`),
 * and with a server that can record that it may save (`personal_memory_write/1`). Without that
 * server it stays off, rather than run with a record that says saving is off. The one decision;
 * the session opener applies it to the environment, the session's settings and the record.
 */
export type ClaudeMemoryUse = "on" | "off" | "off_server_cannot_record";

export function claudeMemoryUse(agent: Pick<AgentConfiguration, "use_personal_memory">, setup: AgentSetupKind, serverRecordsMemoryWrite: boolean): ClaudeMemoryUse {
  if (setup !== "extend" || agent.use_personal_memory !== true) return "off";
  return serverRecordsMemoryWrite ? "on" : "off_server_cannot_record";
}

/**
 * Claude Code's options for a DMW session (agent-profiles.md AP-4, AP-5), passed as
 * `_meta.claudeCode.options` of `session/new`; claude-agent-acp hands them to the Claude
 * Agent SDK.
 *
 * - `managedSettings.allowedMcpServers`: only DMW's server, the turn's skill servers and,
 *   for `extend`, the ticked personal servers load. The list also governs plugin servers
 *   and claude.ai connectors, so unticked ones need no name. A PC with an administrator's
 *   own managed settings drops this tier, as the SDK documents (0.3.300).
 * - `settings.deniedMcpServers`: each server switched off (`switchedOff`) by name too, in
 *   the SDK's settings tier, since a denylist holds from every tier; it covers only the
 *   servers DMW can name, not plugin servers or connectors.
 * - `settings.enabledPlugins`: each plugin switched off is set to `false`, which wins over
 *   the user's settings.
 * - `settings.autoMemoryEnabled`: as the turn's `claudeMemoryUse` decides.
 * - `settings.autoMemoryDirectory`: while memory is off, the session's own folder
 *   (`WorkingFolder.memoryRedirect`). Claude Code lets writes into its auto-memory folder
 *   through without asking, whatever its switch says, so the person's own memory folder
 *   asks like any other write outside the session.
 */
export interface ClaudeSessionMeta {
  readonly claudeCode: {
    readonly options: {
      readonly managedSettings: { readonly allowedMcpServers: readonly { readonly serverName: string }[] };
      readonly settings: {
        readonly autoMemoryEnabled: boolean;
        readonly autoMemoryDirectory?: string;
        readonly deniedMcpServers?: readonly { readonly serverName: string }[];
        readonly enabledPlugins?: Readonly<Record<string, false>>;
      };
    };
  };
}

/** Pure: the `_meta` of `session/new` for Claude Code. `sessionServers` are the ACP servers DMW passes. */
export function claudeSessionMeta(
  agent: AgentConfiguration,
  setup: AgentSetupKind,
  off: SwitchedOff,
  sessionServers: readonly string[],
  memory: ClaudeMemoryUse,
  memoryRedirect: string,
): ClaudeSessionMeta {
  const allowed = [...new Set([...sessionServers, ...(setup === "extend" ? (agent.personal_servers ?? []) : [])])];
  // DMW's own server wins over a personal one of its name; denying that name would deny DMW's own.
  const denied = off.servers.filter((name) => !sessionServers.includes(name));
  return {
    claudeCode: {
      options: {
        managedSettings: { allowedMcpServers: allowed.map((serverName) => ({ serverName })) },
        settings: {
          autoMemoryEnabled: memory === "on",
          ...(memory === "on" ? {} : { autoMemoryDirectory: memoryRedirect }),
          ...(denied.length > 0 ? { deniedMcpServers: denied.map((serverName) => ({ serverName })) } : {}),
          ...(off.plugins.length > 0 ? { enabledPlugins: Object.fromEntries(off.plugins.map((name) => [name, false] as const)) } : {}),
        },
      },
    },
  };
}
