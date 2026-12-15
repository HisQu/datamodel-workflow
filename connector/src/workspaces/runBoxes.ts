import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { claudeAdapter, codexAdapter } from "../config/agentCatalogue.js";
import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { DraftReadOutcome, DmwSkillRecord, McpAccess, TurnStart } from "../protocol/messages.js";
import { removeFolder } from "../storage/folderRemoval.js";
import { boxAgentConfiguration } from "./boxAccess.js";
import { boundedFile } from "./boundedFiles.js";
import { WorkspaceBoundary } from "./workspaceBoundary.js";

/** The draft file of one running turn's step (threads.md T-3b). */
export interface OpenedDraft {
  /** The file's absolute path, in the box's `output/<step>/`; named to the agent. */
  readonly file: string;
  /**
   * What the file holds as the turn starts: nothing; an earlier turn's draft of this step, which the agent checks
   * first and continues; or the result a talk is about (F105), which the agent corrects as asked.
   */
  readonly holds: "nothing" | "earlier_draft" | "talk_result";
}

/** A Run's box as one turn opened it (threads.md T-3c). */
export interface OpenedBox {
  /** The box's absolute path: the agent's working folder, the one folder every profile lets it read and edit. */
  readonly folder: string;
  /** Folders in the box the agent may read but not change: `inputs/` and the skills. */
  readonly readOnly: readonly string[];
  /** Where in the box the turn's skills are, relative to it; `null` for a turn without any. */
  readonly skillsFolder: string | null;
  /** The skills fetched for this turn, by name, version and digest (agent-profiles.md AP-3); empty when the session already had them. */
  readonly skills: readonly DmwSkillRecord[];
  readonly draft: OpenedDraft | null;
}

/** A turn's skills as the server renders them (`GET <mcp>/skills`). */
export interface FetchedSkill {
  readonly name: string;
  readonly skill: string;
  readonly digest: string;
  readonly files: Readonly<Record<string, string>>;
}

/** Fetches the turn's skills with its own MCP credential; supplied by the turn layer. */
export type SkillFetcher = (access: McpAccess, signal: AbortSignal) => Promise<readonly FetchedSkill[]>;

/** The box could not be made ready for the turn; the turn fails before its agent starts. */
export class BoxNotReady extends Error {
  override readonly name: string = "BoxNotReady";
}

/** Its name is what the connector's log records of a turn whose skills were refused (`turn_route_threw`). */
export class SkillFetchRefused extends BoxNotReady {
  override readonly name = "SkillFetchRefused";
}

const draftFileNames: Readonly<Record<NonNullable<TurnStart["draft"]>["output"], string>> = { instance_data: "instance-data.jsonl" };
const inputsFolder = "inputs";
const outputFolder = "output";
const workFolder = "work";
const millisecondsPerDay = 86_400_000;
/** How often a running connector sweeps old boxes, beside its start. */
const sweepIntervalMilliseconds = 3_600_000;

export function runBoxesDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "runs");
}

/** Same allow-list as config/paths.ts; the digest separates lossy and case aliases. */
function safeName(prefix: string, ...ids: string[]): string {
  const safe = (id: string): string => id.replace(/[^A-Za-z0-9_.-]/g, "_").slice(0, 24);
  const digest = createHash("sha256").update(JSON.stringify(ids)).digest("hex").slice(0, 24);
  return `${prefix}-${ids.map(safe).join("-")}-${digest}`;
}

/** A Run's box: one per Thread on this PC, under the connector's data folder, outside every folder of the PC owner. */
export function runBoxFolder(dataDirectory: string, threadId: string): string {
  return path.resolve(runBoxesDirectory(dataDirectory), safeName("run", threadId));
}

/**
 * Where the turn's harness loads skills from, relative to the box (P-10): the agent's own
 * setting, else its adapter's folder. A setting that leaves the box, or names the box itself
 * or one of its own folders, is refused: the folder is replaced each time skills are fetched.
 */
export function skillsDirectoryOf(turn: TurnStart, configuration: ConnectorConfiguration): string {
  const agent = turn.route.kind === "agent" ? configuration.agents[turn.route.agent_id] : undefined;
  const adapterFolder = agent?.adapter === claudeAdapter ? path.join(".claude", "skills") : agent?.adapter === codexAdapter ? path.join(".agents", "skills") : "skills";
  const chosen = agent?.skills_directory ?? adapterFolder;
  const relative = path.normalize(chosen);
  const first = relative.split(path.sep)[0] ?? "";
  if (path.isAbsolute(relative) || [".", "..", "", inputsFolder, outputFolder, workFolder].includes(first)) {
    throw new BoxNotReady(`The agent's skills_directory must be a folder inside the Run's box, outside inputs/, output/ and work/: ${chosen}`);
  }
  return relative;
}

/**
 * Each Run's box (threads.md T-3c): the turn's input blocks as read-only files in `inputs/`,
 * the step's pinned skills in the harness's own skill folder, the step's draft in
 * `output/<step>/`, and `work/` for the agent's own files. Kept across the Run's turns,
 * steps and agents; removed once untouched for `run_box_retention_days`.
 */
export class RunBoxes {
  private readonly running = new Map<string, OpenedBox>();
  private lastSweep = Number.NEGATIVE_INFINITY;

  /** `serverKeepsBoxes`: the server agreed `run_boxes/1`, so skills reach the agent as files here, not through its MCP tools. */
  constructor(
    private readonly dataDirectory: string,
    private readonly configuration: ConnectorConfiguration,
    private readonly fetchSkills: SkillFetcher,
    private readonly serverKeepsBoxes: () => boolean = () => true,
  ) {}

  /**
   * The turn's box, ready before the agent starts. `access`: the session's MCP credential, the
   * turn's own for a new session, else the one its session opened with; with it the step's
   * skills are fetched anew, so a continued session has this step's skills, not the last
   * one's. A refused fetch fails the turn. Every folder written or replaced stays in the box.
   */
  async open(turn: TurnStart, signal: AbortSignal, access: McpAccess | null = turn.mcp): Promise<OpenedBox> {
    const folder = runBoxFolder(this.dataDirectory, turn.thread_id);
    await fs.promises.mkdir(folder, { recursive: true });
    const skillsFolder = skillsDirectoryOf(turn, this.configuration);
    await Promise.all([outputFolder, workFolder].map((name) => boxFolder(folder, name)));
    await writeInputs(folder, path.join(inputsFolder, safeName("step", turn.step_key ?? "turns")), turn);
    // A new session's harness loads the agents' configuration from the box: nothing an earlier session wrote there stays (M-8).
    if (turn.mcp !== null) {
      // Another live session in the box keeps its skills (two agents of one Run share it).
      const kept = [...this.running.values()].flatMap((other) => (other.folder === folder && other.skillsFolder !== null ? [path.join(folder, other.skillsFolder)] : []));
      for (const written of boxAgentConfiguration(folder)) await clearInBox(folder, written, kept);
    }
    const fetching = access !== null && this.serverKeepsBoxes();
    const skills = fetching ? await this.placeSkills(folder, skillsFolder, await this.fetchSkills(access, signal)) : [];
    const opened: OpenedBox = {
      folder,
      readOnly: [path.join(folder, inputsFolder), path.join(folder, skillsFolder)],
      skillsFolder: skills.length > 0 ? skillsFolder : null,
      skills: turn.mcp === null ? [] : skills,
      draft: await openDraft(folder, turn),
    };
    this.running.set(turn.turn_id, opened);
    if (Date.now() - this.lastSweep > sweepIntervalMilliseconds) void this.removeStale(this.configuration.limits.run_box_retention_days);
    return opened;
  }

  /** The turn ended: its box stays for the Run's next turn. */
  close(turnId: string): void {
    this.running.delete(turnId);
  }

  /** The draft of a running turn, as the server asks for it (`draft.read`): its text, SHA-256 and size. */
  async read(turnId: string, maximumBytes: number): Promise<DraftReadOutcome> {
    const draft = this.running.get(turnId)?.draft;
    if (draft === undefined || draft === null) return { kind: "unavailable", reason: "no_turn" };
    const box = this.running.get(turnId)?.folder ?? path.dirname(draft.file);
    // Links count by where they lead: a draft file or folder linked outside the box is not read.
    const checked = await boundedFile(new WorkspaceBoundary(box), draft.file, maximumBytes);
    if (checked.kind === "refused") return { kind: "unavailable", reason: checked.reason === "too_large" ? "too_large" : "no_file" };
    let bytes: Buffer;
    try {
      bytes = await fs.promises.readFile(draft.file);
    } catch {
      return { kind: "unavailable", reason: "no_file" };
    }
    // The agent may have grown it since the check.
    if (bytes.length > maximumBytes) return { kind: "unavailable", reason: "too_large" };
    let text: string;
    try {
      text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    } catch {
      return { kind: "unavailable", reason: "not_text" };
    }
    return { kind: "read", text, sha256: `sha256:${createHash("sha256").update(bytes).digest("hex")}`, size_bytes: bytes.length };
  }

  /** At start, and hourly as turns open: removes each box untouched for `retentionDays`, never one a turn runs in. Never throws. */
  async removeStale(retentionDays: number, now: Date = new Date()): Promise<void> {
    this.lastSweep = now.getTime();
    const parent = runBoxesDirectory(this.dataDirectory);
    const live = new Set([...this.running.values()].map((box) => box.folder));
    let names: string[];
    try {
      names = await fs.promises.readdir(parent);
    } catch {
      return;
    }
    for (const name of names) {
      const folder = path.resolve(parent, name);
      if (live.has(folder)) continue;
      const touched = await newestChange(folder);
      if (touched !== null && now.getTime() - touched > retentionDays * millisecondsPerDay) await removeFolder(folder);
    }
  }

  /** Replaces the skill folder with the fetched skills; every path stays inside its skill's folder. */
  private async placeSkills(folder: string, skillsFolder: string, fetched: readonly FetchedSkill[]): Promise<DmwSkillRecord[]> {
    const skillsRoot = await boxFolder(folder, skillsFolder);
    if (!(await removeFolder(skillsRoot))) throw new SkillFetchRefused("The box's earlier skills could not be removed.");
    for (const skill of fetched) {
      const skillFolder = path.resolve(skillsRoot, skill.name);
      const boundary = new WorkspaceBoundary(skillFolder);
      if (path.dirname(skillFolder) !== path.resolve(skillsRoot)) throw new SkillFetchRefused(`A skill's name is not a folder name: ${skill.name}`);
      for (const [relative, text] of Object.entries(skill.files)) {
        const target = path.resolve(skillFolder, relative);
        if (!boundary.contains(target) || target === skillFolder) throw new SkillFetchRefused(`A skill's file lies outside its folder: ${skill.name}`);
        await fs.promises.mkdir(path.dirname(target), { recursive: true });
        await fs.promises.writeFile(target, text, "utf8");
      }
    }
    return fetched.map((skill) => ({ name: skill.name, version: skill.skill.split("@")[1] ?? skill.skill, sha256: skill.digest }));
  }
}

/**
 * `relative`, a folder in the box, made: a link or file in its way inside the box is removed
 * first, so nothing written there lands outside the box. Throws `BoxNotReady` for a path
 * outside the box or the box itself.
 */
async function boxFolder(box: string, relative: string): Promise<string> {
  const target = path.resolve(box, relative);
  const inside = path.relative(box, target);
  if (inside === "" || inside.startsWith("..") || path.isAbsolute(inside)) throw new BoxNotReady(`Not a folder inside the Run's box: ${relative}`);
  let current = box;
  for (const part of inside.split(path.sep)) {
    current = path.join(current, part);
    const found = await fs.promises.lstat(current).catch(() => null);
    if (found?.isDirectory() === true) continue;
    if (found !== null) await fs.promises.rm(current, { force: true });
    // Another turn of the Run may make it at the same time; a folder is all that counts.
    await fs.promises.mkdir(current).catch((error: unknown) => {
      if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error;
    });
    if (!(await fs.promises.lstat(current)).isDirectory()) throw new BoxNotReady(`Not a folder: ${path.relative(box, current)}`);
  }
  return target;
}

/** Removes `target` from the box but the folders in `kept` and what leads to them; links are removed, never followed. */
async function clearInBox(box: string, target: string, kept: readonly string[]): Promise<void> {
  if (kept.includes(target)) return;
  const holds = kept.some((folder) => folder.startsWith(target + path.sep));
  const found = await fs.promises.lstat(target).catch(() => null);
  if (!holds || found?.isDirectory() !== true) {
    await removeInBox(box, target);
    return;
  }
  for (const entry of await fs.promises.readdir(target)) await clearInBox(box, path.join(target, entry), kept);
}

/** Removes `target`, in the box, without following a link out of it: a link itself is removed, never what it leads to. */
async function removeInBox(box: string, target: string): Promise<void> {
  const found = await fs.promises.lstat(target).catch(() => null);
  if (found === null) return;
  if (!found.isDirectory()) await fs.promises.rm(target, { force: true });
  else if (!(await removeFolder(await boxFolder(box, path.relative(box, target))))) throw new BoxNotReady(`The box's ${path.basename(target)} could not be removed.`);
}

/** One read-only file per input purpose of the turn, replaced each turn. */
async function writeInputs(box: string, relative: string, turn: TurnStart): Promise<void> {
  const folder = await boxFolder(box, relative);
  if (!(await removeFolder(folder))) throw new BoxNotReady("The box's earlier inputs could not be removed.");
  await boxFolder(box, relative);
  const byPurpose = new Map<string, string[]>();
  for (const block of turn.input) byPurpose.set(block.purpose, [...(byPurpose.get(block.purpose) ?? []), block.text]);
  for (const [purpose, texts] of byPurpose) await fs.promises.writeFile(path.join(folder, `${purpose.replaceAll("_", "-")}.md`), texts.join("\n\n"), "utf8");
}

/**
 * The step's draft: a talk's result written over it when the server sends one; else kept when the server says the
 * turn continues it and it holds something; else emptied.
 */
async function openDraft(folder: string, turn: TurnStart): Promise<OpenedDraft | null> {
  if (turn.draft === undefined || turn.draft === null || turn.step_key === null) return null;
  const draftFolder = await boxFolder(folder, path.join(outputFolder, safeName("step", turn.step_key)));
  const file = path.join(draftFolder, draftFileNames[turn.draft.output]);
  // `lstat`: a link in the draft's place is never followed, only replaced by a new file.
  const found = await fs.promises.lstat(file).catch(() => null);
  const start = turn.draft.text ?? null;
  const earlierBytes = start === null && turn.draft.continues && found?.isFile() === true ? found.size : 0;
  if (earlierBytes === 0) {
    if (found !== null) await fs.promises.rm(file, { force: true, recursive: found.isDirectory() });
    await fs.promises.writeFile(file, start ?? "", { encoding: "utf8", flag: "wx" });
  }
  return { file, holds: start !== null ? "talk_result" : earlierBytes > 0 ? "earlier_draft" : "nothing" };
}

/** The newest change time of a folder and anything in it, in milliseconds; `null` if it can't be read. */
async function newestChange(folder: string): Promise<number | null> {
  try {
    const own = (await fs.promises.stat(folder)).mtimeMs;
    const entries = await fs.promises.readdir(folder, { recursive: true });
    const times = await Promise.all(entries.map((entry) => fs.promises.stat(path.join(folder, entry)).then((stat) => stat.mtimeMs, () => 0)));
    return Math.max(own, ...times);
  } catch {
    return null;
  }
}

/**
 * The prompt block that names the box to the agent (T-3c), and its draft (T-3b). Paths stay on
 * the PC, so the connector writes it; the draft's format is in the DMW tools' descriptions.
 */
export function boxPromptText(box: OpenedBox): string {
  const lines = [
    "## Your folder",
    "",
    `You work in ${box.folder}. Read, search and edit files there with your own tools:`,
    `- \`${inputsFolder}/\`: this turn's input as files, to search and reread (read-only).`,
    ...(box.skillsFolder === null ? [] : [`- \`${box.skillsFolder.split(path.sep).join("/")}/\`: this step's skills, one folder each; read a skill's SKILL.md before you use it, and its other files only when you need them (read-only).`]),
    `- \`${workFolder}/\`: notes and files of your own, kept for the Run's later turns.`,
  ];
  if (box.draft !== null) {
    lines.push(
      "",
      `Write this step's output into ${box.draft.file}, one JSON object per line: a few lines at a time, and correct single lines.`,
      "`check_instance_data` checks it exactly as the submission will and names each problem by line; `submit_instance_data` submits it.",
    );
    if (box.draft.holds === "earlier_draft") lines.push("The file holds the draft of an earlier turn of this step that ended without submitting: check it first, then continue it.");
    if (box.draft.holds === "talk_result") lines.push("The file holds the result under review: correct it as asked, check it, then submit it.");
  }
  return lines.join("\n");
}
