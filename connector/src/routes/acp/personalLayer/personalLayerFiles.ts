import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { parse as parseToml } from "smol-toml";

import type { AgentConfiguration } from "../../../config/generated/connectorConfiguration.js";
import type { PersonalLayerRecord } from "../../../protocol/messages.js";

/**
 * Reading a harness's configuration files for the personal layer (agent-profiles.md AP-3).
 * Every value other than a name, a count or a digest is discarded in memory, so no file
 * text, path, argument or MCP configuration value leaves the PC (CN-3).
 */
export interface PersonalLayerFacts {
  readonly record: PersonalLayerRecord;
  /** The user's MCP servers that are not ticked and so are switched off (AP-5). */
  readonly unticked_servers: readonly string[];
  /** The user's enabled plugins that are not ticked and so are switched off (AP-5). */
  readonly unticked_plugins: readonly string[];
  /** The folder's own switch turns the agent's memories on where DMW can't keep them out of a turn (Codex). */
  readonly memories_on: boolean;
}

/**
 * Why DMW does not start a turn with the configuration folder it found: what the harness can't hold
 * to the turn, by name, so the person can tick it, rename it, remove it, switch it off or run DMW only.
 */
export type PersonalSetupRefusal =
  /** The folder turns the agent's memories on (`file`: DMW's own profile's, relative to the data folder; `null`: the person's own). */
  | { readonly kind: "memories_on"; readonly file: string | null }
  /** A personal server takes the name of one of DMW's session servers, which the adapter would skip. */
  | { readonly kind: "server_name_clash"; readonly servers: readonly string[] }
  /** Personal servers the person did not tick, which the harness can't keep off. */
  | { readonly kind: "unticked_servers"; readonly servers: readonly string[] }
  /** DMW's own profile holds servers, in `file` (relative to the connector's data folder). */
  | { readonly kind: "dedicated_profile_servers"; readonly servers: readonly string[]; readonly file: string };

/**
 * One of the person's servers or plugins as the record names it (AP-3, AP-5): `switched_off` is what
 * DMW did, since the person did not tick it; `loaded` stays for servers that don't read `switched_off` yet.
 */
export function personalPart(name: string, ticked: boolean): { readonly name: string; readonly loaded: boolean; readonly switched_off: boolean } {
  return { name, loaded: ticked, switched_off: !ticked };
}

/** What a harness's inspector reads from: the agent's configuration folder and the user's home. */
export interface PersonalLayerSource {
  readonly configurationFolder: string;
  readonly homeFolder: string;
  readonly agent: AgentConfiguration;
}

export type PersonalLayerInspector = (source: PersonalLayerSource) => PersonalLayerFacts;

export interface InstructionFileFact {
  readonly scope: "user";
  readonly sha256: string;
  readonly bytes: number;
}

export function fileDigest(content: Buffer): string {
  return `sha256:${createHash("sha256").update(content).digest("hex")}`;
}

/** A file's digest and size, or null when it is missing or unreadable. */
export function instructionFile(filePath: string): InstructionFileFact | null {
  const content = readFileOrNull(filePath);
  return content === null ? null : { scope: "user", sha256: fileDigest(content), bytes: content.length };
}

/** Each `<folder>/<name>/SKILL.md`, by folder name and the digest of its `SKILL.md`. */
export function skillsIn(folder: string): { name: string; sha256: string }[] {
  let names: string[];
  try {
    names = fs.readdirSync(folder, { withFileTypes: true }).filter((entry) => entry.isDirectory()).map((entry) => entry.name);
  } catch {
    return [];
  }
  return names.flatMap((name) => {
    const content = readFileOrNull(path.join(folder, name, "SKILL.md"));
    return content === null ? [] : [{ name, sha256: fileDigest(content) }];
  });
}

export function readFileOrNull(filePath: string): Buffer | null {
  try {
    return fs.readFileSync(filePath);
  } catch {
    return null;
  }
}

/** A JSON file's top-level object, or null; the caller keeps only names from it. */
export function readJsonObject(filePath: string): Record<string, unknown> | null {
  const content = readFileOrNull(filePath);
  if (content === null) return null;
  try {
    const parsed: unknown = JSON.parse(content.toString("utf8"));
    return isRecord(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

/** A TOML file's top-level table, empty when it is missing or unreadable; the caller keeps only names and settings from it. */
export function readTomlFile(filePath: string): Record<string, unknown> {
  const content = readFileOrNull(filePath);
  if (content === null) return {};
  try {
    return parseToml(content.toString("utf8"));
  } catch {
    return {};
  }
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

/** Hook entries per event: `{event: [{hooks: [...]}]}` counts the inner hooks. */
export function hookCounts(hooks: unknown): Record<string, number> {
  if (!isRecord(hooks)) return {};
  const counts: Record<string, number> = {};
  for (const [event, matchers] of Object.entries(hooks)) {
    if (!Array.isArray(matchers)) continue;
    counts[event] = matchers.reduce<number>((sum, matcher) => sum + (isRecord(matcher) && Array.isArray(matcher["hooks"]) ? matcher["hooks"].length : 1), 0);
  }
  return counts;
}

export function sortedByName<T extends { readonly name: string }>(entries: readonly T[]): T[] {
  return [...entries].sort((left, right) => left.name.localeCompare(right.name));
}
