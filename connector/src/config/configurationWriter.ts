import fs from "node:fs";
import path from "node:path";

import { parse as parseToml, stringify as stringifyToml } from "smol-toml";

import { writeTextFileAtomically } from "../storage/atomicJsonFile.js";
import { ExclusiveLock, LockBusyError } from "../storage/exclusiveLock.js";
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
    return this.mutate((text) => {
      const current = parseConfiguration(text, this.configurationFile);
      if (current.servers.some((server) => parseServerOrigin(server.origin) === origin)) return text;
      return appendBlock(text, ["[[servers]]", stringifyToml({ origin }).trim()]);
    });
  }

  /**
   * Removes the server's `[[servers]]` table, which pairing added (`forget`, F118). Only a file that
   * then names every other server still, and this one no longer, is written; anything else is left
   * to the owner.
   */
  removeServer(serverUrl: string): ConfigurationChange {
    const origin = parseServerOrigin(serverUrl);
    return this.mutate((text) => {
      const current = parseConfiguration(text, this.configurationFile).servers.map((server) => parseServerOrigin(server.origin));
      if (!current.includes(origin)) return text;
      const unsafe = new ConfigurationError(this.configurationFile, [`the server ${origin} is written in a way DMW cannot remove safely; remove its [[servers]] entry by hand`]);
      const edited = withoutServerTable(text, origin);
      if (edited === null) throw unsafe;
      const remaining = parseConfiguration(edited, this.configurationFile).servers.map((server) => parseServerOrigin(server.origin));
      if (remaining.length !== current.length - 1 || remaining.includes(origin)) throw unsafe;
      return edited;
    });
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

  /**
   * Points the agent at the program the PC owner chose on the PC's page, under the variable its
   * adapter reads (`[agents.<id>.env] <variable>`), and chooses their own install
   * (`program = "own"`); `null` removes only the path, so the connector finds the program again.
   * Both are written at once or not at all: an `env` the owner wrote inline, or an env table
   * without the agent's own, stays theirs to change.
   */
  setAgentProgramPath(agentId: string, variable: string, programPath: string | null): ConfigurationChange {
    return this.mutate((text) => {
      const withPath = this.withAgentEnvironment(text, agentId, variable, programPath);
      return programPath === null ? withPath : this.withAgentKey(withPath, agentId, "program", "own", (table) => table?.["program"]);
    });
  }

  /** Chooses the agent's permission mode (`[agents.<id>] permission_mode`, TA-3): one of the modes the agent offers. */
  setAgentPermissionMode(agentId: string, mode: string): ConfigurationChange {
    return this.setAgentKey(agentId, "permission_mode", mode, (table) => table?.["permission_mode"]);
  }

  /**
   * Writes the agent's setup (`[agents.<id>] profile`, agent-profiles.md AP-1) only if the file, read
   * inside the lock, has none for it yet: `unchanged` when another process wrote one first, whatever its
   * value. The one-time setup migration writes it so (agentSetupMigration.ts).
   */
  setAgentProfileUnlessWritten(agentId: string, profile: "user" | "dedicated"): ConfigurationChange {
    return this.mutate((text) => (this.ownAgentTable(text, agentId)?.["profile"] !== undefined ? text : this.withAgentKey(text, agentId, "profile", profile, (table) => table?.["profile"])));
  }

  /** The agent's own table as the file writes it, without the built-in agent's keys; `undefined` without one. */
  agentTableAsWritten(agentId: string): Readonly<Record<string, unknown>> | undefined {
    return agentTableOf(this.read(), this.configurationFile, agentId);
  }

  private setAgentKey(agentId: string, key: string, value: boolean | string, current: (table: Record<string, unknown> | undefined) => unknown): ConfigurationChange {
    return this.mutate((text) => this.withAgentKey(text, agentId, key, value, current));
  }

  /**
   * The text with one key of the agent's table set, whose value as the file reads it `current`
   * tells (defaults applied, or `undefined` for a key without one); the same text when it says so
   * already. A built-in agent needs no table; any other agent must be in the file already.
   */
  private withAgentKey(text: string, agentId: string, key: string, value: boolean | string, current: (table: Record<string, unknown> | undefined) => unknown): string {
    const ownTable = this.ownAgentTable(text, agentId);
    if (current(ownTable) === value) return text;
    const edited = withTableLine(text, this.configurationFile, agentTable(agentId), `${key} = ${stringifyToml({ value }).replace(/^value = /, "").trim()}`, ownTable !== undefined);
    // A line edit can miss: a matching line inside a multi-line string, a table written inline.
    // Only a file that says what was asked is written; anything else is left to the owner.
    if (current(agentTableOf(edited, this.configurationFile, agentId)) !== value) {
      throw new ConfigurationError(this.configurationFile, [`agents.${agentId} is written in a way DMW cannot change safely; set ${key} there by hand`]);
    }
    return edited;
  }

  /** The text with one variable of the agent's environment (`[agents.<id>.env]`) set, or removed with `null`. */
  private withAgentEnvironment(text: string, agentId: string, name: string, value: string | null): string {
    const ownTable = this.ownAgentTable(text, agentId);
    const current = (table: Record<string, unknown> | undefined): unknown => (table?.["env"] as Record<string, unknown> | undefined)?.[name] ?? null;
    if (current(ownTable) === value) return text;
    const table = agentEnvironmentTable(agentId);
    const setting = `${name} = ${stringifyToml({ value }).replace(/^value = /, "").trim()}`;
    const edited = value === null ? withoutTableLine(text, table, name)
      // An agent without a table gets its own beside the env one, where its other keys are set.
      : ownTable === undefined ? appendBlock(text, [agentTable(agentId).header, "", table.header, setting])
      : withTableLine(text, this.configurationFile, table, setting, ownTable["env"] !== undefined);
    if (edited === null || current(agentTableOf(edited, this.configurationFile, agentId)) !== value) {
      throw new ConfigurationError(this.configurationFile, [`agents.${agentId}.env is written in a way DMW cannot change safely; set ${name} there by hand`]);
    }
    return edited;
  }

  /** The agent's own table as the text writes it; refuses an agent that is neither built in nor in the file. */
  private ownAgentTable(text: string, agentId: string): Record<string, unknown> | undefined {
    const ownTable = agentTableOf(text, this.configurationFile, agentId);
    if (ownTable === undefined && !isBuiltInAgent(agentId)) {
      throw new ConfigurationError(this.configurationFile, [`no agent named ${agentId}`]);
    }
    return ownTable;
  }

  /**
   * Sets the PC's agents at once (`[limits] agents_at_once`, connector.md CN-14): a number, or
   * `"unlimited"`. The two limits it replaced, where the file still names them, stay as comments.
   */
  setAgentsAtOnce(value: number | "unlimited"): ConfigurationChange {
    return this.mutate((text) => {
      const limits = limitsTableOf(text, this.configurationFile);
      const retired = limits !== undefined && retiredLimitKeys.some((key) => key in limits);
      if (limits?.["agents_at_once"] === value && !retired) return text;
      const setting = `agents_at_once = ${stringifyToml({ value }).replace(/^value = /, "").trim()}`;
      const edited = withRetiredLimitsCommented(withTableLine(text, this.configurationFile, limitsTable, setting, limits !== undefined));
      if (limitsTableOf(edited, this.configurationFile)?.["agents_at_once"] !== value) {
        throw new ConfigurationError(this.configurationFile, ["[limits] is written in a way DMW cannot change safely; set agents_at_once there by hand"]);
      }
      return edited;
    });
  }

  /** Every agent the file has a table for, turned off or not. */
  configuredAgentIds(): string[] {
    const text = this.read();
    parseConfiguration(text, this.configurationFile);
    return Object.keys((parseToml(text) as { agents?: Record<string, unknown> }).agents ?? {});
  }

  /**
   * One change: under the file's lock (`withConfigurationLock`), the file as it is now, edited, and
   * written only if `edit` changed it and the result loads. An `edit` that throws changes nothing.
   */
  private mutate(edit: (text: string) => string): ConfigurationChange {
    return withConfigurationLock(this.configurationFile, () => {
      const text = this.read();
      const edited = edit(text);
      if (edited === text) return "unchanged";
      parseConfiguration(edited, this.configurationFile);
      writeTextFileAtomically(this.configurationFile, edited);
      return "changed";
    });
  }

  private read(): string {
    return fs.existsSync(this.configurationFile) ? fs.readFileSync(this.configurationFile, "utf8") : "";
  }
}

/** How long a change waits for another's; another holds the lock only for one read, edit and write. */
const lockWaitMilliseconds = 2000;

/** The lock beside the file, `connector.toml.lock`, that every change of it holds: `forget` removes it with the file. */
export function configurationLockFile(configurationFile: string): string {
  return `${configurationFile}.lock`;
}

/**
 * Runs `change` holding the configuration file's lock (`storage/exclusiveLock.ts`), so changes from
 * several processes, the PC's page, `agents`, pairing and moving an older connector's file, never
 * lose one another (C1-P9, agreed 7 Nov). A lock still taken after the wait is the person's to retry.
 */
export function withConfigurationLock<T>(configurationFile: string, change: () => T): T {
  fs.mkdirSync(path.dirname(configurationFile), { recursive: true });
  let lock: ExclusiveLock;
  try {
    lock = ExclusiveLock.acquire(configurationLockFile(configurationFile), lockWaitMilliseconds);
  } catch (error) {
    if (error instanceof LockBusyError) throw new ConfigurationError(configurationFile, ["another DMW Connector is changing this file; try again"]);
    throw error;
  }
  try {
    return change();
  } finally {
    lock.release();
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

/** A table `withTableLine` edits: how it is written when added, and how its header line is found. */
interface TableHeader {
  readonly header: string;
  readonly matches: (line: string) => boolean;
}

/** `[agents.<id>]` or `[agents.<id>.env]`, its id bare or quoted. */
const agentHeader = /^\s*\[\s*agents\s*\.\s*(?:"([^"]+)"|'([^']+)'|([A-Za-z0-9_-]+))\s*(\.\s*env\s*)?\]\s*(?:#.*)?$/;

function agentTable(agentId: string): TableHeader {
  return agentHeaderOf(agentId, false);
}

/** The agent's `env` table, its own table below the agent's. */
function agentEnvironmentTable(agentId: string): TableHeader {
  return agentHeaderOf(agentId, true);
}

function agentHeaderOf(agentId: string, environment: boolean): TableHeader {
  return {
    header: environment ? `[agents.${agentId}.env]` : `[agents.${agentId}]`,
    matches: (line) => {
      const match = agentHeader.exec(line);
      return match !== null && (match[1] ?? match[2] ?? match[3]) === agentId && (match[4] !== undefined) === environment;
    },
  };
}

const limitsTable: TableHeader ={ header: "[limits]", matches: (line) => /^\s*\[\s*limits\s*\]\s*(?:#.*)?$/.test(line) };

/** The limits `agents_at_once` replaced (CN-14), read into it while the file names them. */
const retiredLimitKeys = ["maximum_agent_processes", "maximum_concurrent_turns"] as const;

/** The `[limits]` table as the file writes it, or `undefined` without one; a broken file is reported, never edited. */
function limitsTableOf(text: string, configurationFile: string): Record<string, unknown> | undefined {
  parseConfiguration(text, configurationFile);
  return (parseToml(text) as { limits?: Record<string, unknown> }).limits;
}

/** The text with the retired limits' lines in `[limits]` kept as comments. */
function withRetiredLimitsCommented(text: string): string {
  const lines = text.split(/\r?\n/);
  const header = lines.findIndex((line) => limitsTable.matches(line));
  if (header === -1) return text;
  let end = lines.findIndex((line, index) => index > header && tableHeader.test(line));
  if (end === -1) end = lines.length;
  for (let index = header + 1; index < end; index += 1) {
    const line = lines[index] ?? "";
    if (retiredLimitKeys.some((key) => new RegExp(`^\\s*${key}\\s*=`).test(line))) lines[index] = `# ${line.trim()}  (agents_at_once replaces it)`;
  }
  return lines.join(lineBreakOf(text));
}

/**
 * The text without the `[[servers]]` table whose `origin` is `origin`, and the blank line before it;
 * `null` when no such table is written on its own lines.
 */
function withoutServerTable(text: string, origin: string): string | null {
  const lines = text.split(/\r?\n/);
  for (let header = 0; header < lines.length; header += 1) {
    if (!/^\s*\[\[\s*servers\s*\]\]\s*(?:#.*)?$/.test(lines[header] ?? "")) continue;
    let end = lines.findIndex((line, index) => index > header && tableHeader.test(line));
    if (end === -1) end = lines.length;
    let written: unknown;
    try {
      written = (parseToml(lines.slice(header + 1, end).join("\n")) as { origin?: unknown }).origin;
    } catch {
      continue;
    }
    // The origin as parseServerOrigin writes it, without its checks: this only finds the table.
    if (typeof written !== "string" || !URL.canParse(written) || new URL(written).origin.toLowerCase() !== origin) continue;
    const start = header > 0 && (lines[header - 1] ?? "").trim() === "" ? header - 1 : header;
    // Comments and blank lines after the table's last line belong to what follows, as a comment
    // written above the next table does.
    let last = end;
    while (last > header + 1 && isBlankOrComment(lines[last - 1] ?? "")) last -= 1;
    lines.splice(start, last - start);
    return lines.join(lineBreakOf(text));
  }
  return null;
}

function isBlankOrComment(line: string): boolean {
  const trimmed = line.trim();
  return trimmed === "" || trimmed.startsWith("#");
}

/** The text without the `key = …` line in the table; `null` when the table isn't written on its own lines. */
function withoutTableLine(text: string, table: TableHeader, key: string): string | null {
  const lines = text.split(/\r?\n/);
  const header = lines.findIndex((line) => table.matches(line));
  if (header === -1) return null;
  let end = lines.findIndex((line, index) => index > header && tableHeader.test(line));
  if (end === -1) end = lines.length;
  const existing = lines.findIndex((line, index) => index > header && index < end && new RegExp(`^\\s*${key}\\s*=`).test(line));
  if (existing === -1) return null;
  lines.splice(existing, 1);
  return lines.join(lineBreakOf(text));
}

/** Sets `setting` (`key = value`) in the table, adding the table at the end if the file has none. */
function withTableLine(text: string, configurationFile: string, table: TableHeader, setting: string, hasTable: boolean): string {
  const key = setting.slice(0, setting.indexOf(" "));
  if (!hasTable) return appendBlock(text, [table.header, setting]);
  const lineBreak = lineBreakOf(text);
  const lines = text.split(/\r?\n/);
  const header = lines.findIndex((line) => table.matches(line));
  if (header === -1) {
    const name = table.header.slice(1, -1);
    throw new ConfigurationError(configurationFile, [`${name} is not written as its own ${table.header} table; set ${key} there by hand`]);
  }
  let end = lines.findIndex((line, index) => index > header && tableHeader.test(line));
  if (end === -1) end = lines.length;
  const existing = lines.findIndex((line, index) => index > header && index < end && new RegExp(`^\\s*${key}\\s*=`).test(line));
  if (existing === -1) lines.splice(header + 1, 0, setting);
  else lines[existing] = `${/^\s*/.exec(lines[existing] ?? "")?.[0] ?? ""}${setting}`;
  return lines.join(lineBreak);
}
