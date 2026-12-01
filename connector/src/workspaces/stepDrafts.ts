import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import type { DraftReadOutcome, TurnStart } from "../protocol/messages.js";
import { removeFolder } from "../storage/folderRemoval.js";
import { boundedFile } from "./boundedFiles.js";
import { WorkspaceBoundary } from "./workspaceBoundary.js";

/** The draft file of one running turn's step (threads.md T-3b). */
export interface OpenedDraft {
  /** The file's absolute path: named to the agent, and the one file every profile lets it read and edit (CN-8). */
  readonly file: string;
  /** It holds an earlier turn's draft of this step, which the agent checks first and continues. */
  readonly continued: boolean;
}

const draftFileNames: Readonly<Record<NonNullable<TurnStart["draft"]>["output"], string>> = { instance_data: "instance-data.jsonl" };
const millisecondsPerDay = 86_400_000;

export function stepDraftsDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "step-drafts");
}

/** Same allow-list as the session folders; the digest separates lossy and case aliases. */
function draftFolderName(threadId: string, stepKey: string): string {
  const safe = (id: string): string => id.replace(/[^A-Za-z0-9_.-]/g, "_").slice(0, 24);
  const digest = createHash("sha256").update(JSON.stringify([threadId, stepKey])).digest("hex").slice(0, 24);
  return `thread-${safe(threadId)}-${safe(stepKey)}-${digest}`;
}

/**
 * Each step's draft file, one per Run and step key, in a folder the connector owns under its
 * data folder: outside every workspace and session folder, so nothing is written into the
 * PC owner's folders, and kept when a turn ends, so the step's next turn continues it. The
 * server decides whether it does (`continues`); otherwise the file is emptied first.
 */
export class StepDrafts {
  private readonly running = new Map<string, OpenedDraft>();

  constructor(private readonly dataDirectory: string) {}

  /** The turn's draft, ready before the agent starts; `null` for a turn without one. */
  async open(turn: TurnStart): Promise<OpenedDraft | null> {
    if (turn.draft === undefined || turn.draft === null || turn.step_key === null) return null;
    const folder = path.join(stepDraftsDirectory(this.dataDirectory), draftFolderName(turn.thread_id, turn.step_key));
    const file = path.join(folder, draftFileNames[turn.draft.output]);
    await fs.promises.mkdir(folder, { recursive: true });
    let earlierBytes = 0;
    if (turn.draft.continues) {
      earlierBytes = await fs.promises.stat(file).then((stat) => (stat.isFile() ? stat.size : 0), () => 0);
    }
    if (earlierBytes === 0) await fs.promises.writeFile(file, "", "utf8");
    const opened: OpenedDraft = { file, continued: earlierBytes > 0 };
    this.running.set(turn.turn_id, opened);
    return opened;
  }

  /** The turn ended: its file stays for the step's next turn. */
  close(turnId: string): void {
    this.running.delete(turnId);
  }

  /** The draft of a running turn, as the server asks for it (`draft.read`): its text, SHA-256 and size. */
  async read(turnId: string, maximumBytes: number): Promise<DraftReadOutcome> {
    const opened = this.running.get(turnId);
    if (opened === undefined) return { kind: "unavailable", reason: "no_turn" };
    const checked = await boundedFile(new WorkspaceBoundary(path.dirname(opened.file)), opened.file, maximumBytes);
    if (checked.kind === "refused") return { kind: "unavailable", reason: checked.reason === "too_large" ? "too_large" : "no_file" };
    let bytes: Buffer;
    try {
      bytes = await fs.promises.readFile(opened.file);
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

  /** At start: removes each step's draft folder untouched for `retentionDays`. Never throws. */
  async removeStale(retentionDays: number, now: Date = new Date()): Promise<void> {
    const parent = stepDraftsDirectory(this.dataDirectory);
    let names: string[];
    try {
      names = await fs.promises.readdir(parent);
    } catch {
      return;
    }
    for (const name of names) {
      const folder = path.join(parent, name);
      const touched = await newestChange(folder);
      if (touched !== null && now.getTime() - touched > retentionDays * millisecondsPerDay) await removeFolder(folder);
    }
  }
}

/** The newest change time of a folder and the files in it, in milliseconds; `null` if it can't be read. */
async function newestChange(folder: string): Promise<number | null> {
  try {
    const own = (await fs.promises.stat(folder)).mtimeMs;
    const entries = await fs.promises.readdir(folder);
    const times = await Promise.all(entries.map((entry) => fs.promises.stat(path.join(folder, entry)).then((stat) => stat.mtimeMs, () => 0)));
    return Math.max(own, ...times);
  } catch {
    return null;
  }
}

/** The prompt block that names the draft to the agent; the format is in the DMW tools' descriptions (the server's). */
export function draftPromptText(draft: OpenedDraft): string {
  const lines = [
    "## Your draft file",
    "",
    `Write this step's output into ${draft.file}, one JSON object per line, with your own file tools: a few lines at a time, and correct single lines.`,
    "`check_instance_data` checks it exactly as the submission will and names each problem by line; `submit_instance_data` submits it.",
  ];
  if (draft.continued) lines.push("", "The file holds the draft of an earlier turn of this step that ended without submitting: check it first, then continue it.");
  return lines.join("\n");
}
