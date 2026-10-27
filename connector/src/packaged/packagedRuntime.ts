import { isSea } from "node:sea";
import { fileURLToPath } from "node:url";

/**
 * Whether this process is the single-executable connector (F47, plan CI-3): then
 * `process.execPath` is the connector itself, not a Node to run scripts with.
 */
export function isPackaged(): boolean {
  return isSea();
}

/** A command that starts this program again. */
export interface SelfCommand {
  readonly command: string;
  readonly args: readonly string[];
}

/**
 * The connector started again with `args` (CI-2.2): the executable itself when packaged,
 * else Node with the CLI's script. Every child the connector runs as itself goes through
 * here: the MCP bridge, the ACP adapters and Node item tools.
 */
export function selfCommand(args: readonly string[]): SelfCommand {
  if (isPackaged()) return { command: process.execPath, args };
  return { command: process.execPath, args: [fileURLToPath(new URL("../cli/main.js", import.meta.url)), ...args] };
}
