import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { AgentSetupKind } from "../../protocol/messages.js";

/**
 * Claude Code's options for a DMW session (agent-profiles.md AP-4, AP-5), passed as
 * `_meta.claudeCode.options` of `session/new`; claude-agent-acp hands them to the Claude
 * Agent SDK.
 *
 * - `managedSettings.allowedMcpServers`: only DMW's server, the turn's skill servers and,
 *   for `extend`, the ticked personal servers load. The list also governs plugin servers
 *   and claude.ai connectors, so unticked ones need no name. An administrator's own
 *   managed settings on the PC take precedence, as the SDK documents.
 * - `settings.enabledPlugins`: each plugin switched off (`switchedOff`) is set to `false`
 *   in the SDK's settings tier, which wins over the user's settings.
 * - `settings.autoMemoryEnabled`: off unless the user opted in for `extend`;
 *   `CLAUDE_CODE_DISABLE_AUTO_MEMORY` in the environment says the same (adapterLaunch).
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
        readonly enabledPlugins?: Readonly<Record<string, false>>;
      };
    };
  };
}

/** Pure: the `_meta` of `session/new` for Claude Code. `sessionServers` are the ACP servers DMW passes. */
export function claudeSessionMeta(
  agent: AgentConfiguration,
  setup: AgentSetupKind,
  pluginsOff: readonly string[],
  sessionServers: readonly string[],
  memoryRedirect: string,
): ClaudeSessionMeta {
  const extend = setup === "extend";
  const allowed = [...new Set([...sessionServers, ...(extend ? (agent.personal_servers ?? []) : [])])];
  const memoryOn = extend && agent.use_personal_memory === true;
  return {
    claudeCode: {
      options: {
        managedSettings: { allowedMcpServers: allowed.map((serverName) => ({ serverName })) },
        settings: {
          autoMemoryEnabled: memoryOn,
          ...(memoryOn ? {} : { autoMemoryDirectory: memoryRedirect }),
          ...(pluginsOff.length > 0 ? { enabledPlugins: Object.fromEntries(pluginsOff.map((name) => [name, false] as const)) } : {}),
        },
      },
    },
  };
}
