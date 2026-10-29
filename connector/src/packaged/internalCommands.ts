import { pathToFileURL } from "node:url";

import { claudeAdapter, codexAdapter } from "../config/agentCatalogue.js";

/**
 * The commands the connector runs only as its own child (plan CI-2.2, CI-4.1), or its installer
 * runs (`__user-path`, F118). They are dispatched before the command line loads, so a Node tool's
 * process, which runs under the permission model, loads nothing it does not need.
 */
export const internalCommandNames = ["__adapter", "__node-tool", "__user-path"] as const;
export type InternalCommandName = (typeof internalCommandNames)[number];

export function isInternalCommand(command: string | undefined): command is InternalCommandName {
  return (internalCommandNames as readonly (string | undefined)[]).includes(command);
}

/**
 * The ACP adapters the connector carries, by package. Each runs on import, so each is
 * imported only in its own process. The specifiers are literal: the packaging script
 * replaces each with the adapter's own embedded bundle.
 */
const adapterEntries: Readonly<Record<string, () => Promise<unknown>>> = {
  [claudeAdapter]: () => import("@agentclientprotocol/claude-agent-acp/dist/index.js"),
  [codexAdapter]: () => import("@agentclientprotocol/codex-acp/dist/index.js"),
};

export function isCarriedAdapter(packageName: string): boolean {
  return Object.hasOwn(adapterEntries, packageName);
}

/**
 * Runs an internal command. `__adapter <package> [args…]` hands the rest of the arguments
 * to the adapter as if it were started as its own script; `__node-tool <file>` imports a
 * Node item tool, whose permission flags arrive in `NODE_OPTIONS` (nodeToolRuntime.ts).
 * Returns an exit code for a call it cannot run; otherwise the adapter or tool owns the process.
 */
export async function runInternalCommand(command: InternalCommandName, args: readonly string[]): Promise<number | null> {
  if (command === "__user-path") return (await import("./userPath.js")).runUserPathCommand(args);
  const [target] = args;
  if (target === undefined) return 2;
  // Keep [runtime, script] and drop the internal command and its target, so the adapter or
  // tool sees the argument shape it expects.
  process.argv.splice(2, 2);
  if (command === "__node-tool") {
    await import(pathToFileURL(target).href);
    return null;
  }
  const load = adapterEntries[target];
  if (load === undefined) return 2;
  await load();
  return null;
}
