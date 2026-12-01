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
 * - `settings.permissions.blockReadsOutsideWorkingDirectories`: Claude Code's own file tools
 *   read nothing outside the Run's box and the folders added beside it (threads.md T-3c;
 *   Claude Code 2.1.257 or newer).
 * - `settings.sandbox`: where the session may run programs only sandboxed (`execute =
 *   "sandboxed"` on Linux and macOS), Claude Code's OS sandbox, with no way out of it; its
 *   commands write into the box only, never into `denyWrite` (the box's read-only folders,
 *   the agents' configuration and the profile's own folder).
 */
export interface ClaudeSessionMeta {
  readonly claudeCode: {
    readonly options: {
      readonly managedSettings: { readonly allowedMcpServers: readonly { readonly serverName: string }[] };
      readonly settings: {
        readonly autoMemoryEnabled: boolean;
        readonly autoMemoryDirectory?: string;
        readonly enabledPlugins?: Readonly<Record<string, false>>;
        readonly permissions: { readonly blockReadsOutsideWorkingDirectories: true };
        readonly sandbox?: { readonly enabled: true; readonly allowUnsandboxedCommands: false; readonly filesystem: { readonly denyWrite: readonly string[] } };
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
  /** `null`: no sandbox; else the paths its commands may not write. */
  sandboxDenyWrite: readonly string[] | null = null,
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
          permissions: { blockReadsOutsideWorkingDirectories: true },
          ...(sandboxDenyWrite === null ? {} : { sandbox: { enabled: true, allowUnsandboxedCommands: false, filesystem: { denyWrite: [...sandboxDenyWrite] } } as const }),
        },
      },
    },
  };
}
