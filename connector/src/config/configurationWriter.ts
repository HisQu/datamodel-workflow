import fs from "node:fs";

import { parse as parseToml, stringify as stringifyToml } from "smol-toml";

import { writeTextFileAtomically } from "../storage/atomicJsonFile.js";
import { isBuiltInAgent } from "./agentCatalogue.js";
import { ConfigurationError, parseConfiguration } from "./loadConfiguration.js";
import { parseServerOrigin } from "./serverOrigin.js";

export type ConfigurationChange = "changed" | "unchanged";

/**
 * The one writer of `connector.toml` (F49, F57): pairing adds its server and the setup's
 * program choices, and the PC owner turns agents on and off and chooses their program and
 * permission mode, without editing the file by hand. It changes only the lines it
 * owns, so the owner's comments and layout stay, and it writes nothing that would not load.
 */
export class ConfigurationWriter {
  constructor(private readonly configurationFile: string) {}

  /** Adds `[[servers]] origin = …` unless the file names that server already. */
  addServer(serverUrl: string): ConfigurationChange {
    const origin = parseServerOrigin(serverUrl);
    const text = this.read();
    const current = parseConfiguration(text, this.configurationFile);
    if (current.servers.some((server) => parseServerOrigin(server.origin) === origin)) return "unchanged";
    this.write(appendBlock(text, ["[[servers]]", stringifyToml({ origin }).trim()]));
    return "changed";
  }

  /**
   * Turns an agent on or off (`[agents.<id>] enabled`). A built-in agent needs no table to
   * be on; any other agent must be in the file already.
   */
  setAgentEnabled(agentId: string, enabled: boolean): ConfigurationChange {
    return this.setAgentKey(agentId, "enabled", enabled, (table) => table?.["enabled"] !== false);
  }

  /**
   * Chooses the agent's program (`[agents.<id>] program`): `bundled` or `own`. The choice is
   * written even where it matches what an unset one runs: a chosen bundled program is downloaded
   * by the connector itself (`downloadsByItself`).
   */
  setAgentProgram(agentId: string, program: "bundled" | "own"): ConfigurationChange {
    return this.setAgentKey(agentId, "program", program, (table) => table?.["program"]);
  }

  /** Chooses the agent's permission mode (`[agents.<id>] permission_mode`, TA-3): one of the modes the agent offers. */
  setAgentPermissionMode(agentId: string, mode: string): ConfigurationChange {
    return this.setAgentKey(agentId, "permission_mode", mode, (table) => table?.["permission_mode"]);
  }

  /**
   * Sets one key of the agent's table, whose value as the file reads it `current` tells
   * (defaults applied, or `undefined` for a key without one). A built-in agent needs no table;
   * any other agent must be in the file already.
   */
  private setAgentKey(agentId: string, key: string, value: boolean | string, current: (table: Record<string, unknown> | undefined) => unknown): ConfigurationChange {
    const text = this.read();
    const ownTable = agentTableOf(text, this.configurationFile, agentId);
    if (ownTable === undefined && !isBuiltInAgent(agentId)) {
      throw new ConfigurationError(this.configurationFile, [`no agent named ${agentId}`]);
    }
    if (current(ownTable) === value) return "unchanged";
    const edited = withAgentLine(text, this.configurationFile, agentId, `${key} = ${stringifyToml({ value }).replace(/^value = /, "").trim()}`, ownTable !== undefined);
    // A line edit can miss: a matching line inside a multi-line string, a table written inline.
    // Only a file that says what was asked is written; anything else is left to the owner.
    if (current(agentTableOf(edited, this.configurationFile, agentId)) !== value) {
      throw new ConfigurationError(this.configurationFile, [`agents.${agentId} is written in a way DMW cannot change safely; set ${key} there by hand`]);
    }
    this.write(edited);
    return "changed";
  }

  /** Every agent the file has a table for, turned off or not. */
  configuredAgentIds(): string[] {
    const text = this.read();
    parseConfiguration(text, this.configurationFile);
    return Object.keys((parseToml(text) as { agents?: Record<string, unknown> }).agents ?? {});
  }

  private read(): string {
    return fs.existsSync(this.configurationFile) ? fs.readFileSync(this.configurationFile, "utf8") : "";
  }

  private write(text: string): void {
    parseConfiguration(text, this.configurationFile);
    writeTextFileAtomically(this.configurationFile, text);
  }
}

/** The agent's own table as the file writes it, or `undefined` without one. */
function agentTableOf(text: string, configurationFile: string, agentId: string): Record<string, unknown> | undefined {
  // Validates the whole file first: a broken file is reported, never edited.
  parseConfiguration(text, configurationFile);
  const agents = (parseToml(text) as { agents?: Record<string, Record<string, unknown> | undefined> }).agents;
  return agents?.[agentId];
}

function lineBreakOf(text: string): string {
  return text.includes("\r\n") ? "\r\n" : "\n";
}

function appendBlock(text: string, lines: readonly string[]): string {
  const lineBreak = lineBreakOf(text);
  const separator = text === "" ? "" : text.endsWith(lineBreak) ? lineBreak : `${lineBreak}${lineBreak}`;
  return `${text}${separator}${lines.join(lineBreak)}${lineBreak}`;
}

const tableHeader = /^\s*\[\s*[^\]]/;

function isHeaderOf(line: string, agentId: string): boolean {
  const match = /^\s*\[\s*agents\s*\.\s*(?:"([^"]+)"|'([^']+)'|([A-Za-z0-9_-]+))\s*\]\s*(?:#.*)?$/.exec(line);
  return match !== null && (match[1] ?? match[2] ?? match[3]) === agentId;
}

/** Sets `setting` (`key = value`) in the agent's `[agents.<id>]` table, adding the table at the end if it has none. */
function withAgentLine(text: string, configurationFile: string, agentId: string, setting: string, hasTable: boolean): string {
  const key = setting.slice(0, setting.indexOf(" "));
  if (!hasTable) return appendBlock(text, [`[agents.${agentId}]`, setting]);
  const lineBreak = lineBreakOf(text);
  const lines = text.split(/\r?\n/);
  const header = lines.findIndex((line) => isHeaderOf(line, agentId));
  if (header === -1) {
    throw new ConfigurationError(configurationFile, [`agents.${agentId} is not written as its own [agents.${agentId}] table; set ${key} there by hand`]);
  }
  let end = lines.findIndex((line, index) => index > header && tableHeader.test(line));
  if (end === -1) end = lines.length;
  const existing = lines.findIndex((line, index) => index > header && index < end && new RegExp(`^\\s*${key}\\s*=`).test(line));
  if (existing === -1) lines.splice(header + 1, 0, setting);
  else lines[existing] = `${/^\s*/.exec(lines[existing] ?? "")?.[0] ?? ""}${setting}`;
  return lines.join(lineBreak);
}
