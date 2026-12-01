import fs from "node:fs";
import path from "node:path";

import type { GtaToolDefinition } from "../../gta/gtaContract.js";
import type { OpenedBox } from "../../workspaces/runBoxes.js";
import { WorkspaceBoundary } from "../../workspaces/workspaceBoundary.js";

/**
 * An API-key route's file tools, on the Run's box only (threads.md T-3c). There the connector
 * is the agent's harness, so it gives the LLM what an agent's own file tools give: list,
 * read, search, write and replace, with paths relative to the box. They reach nothing outside
 * it and change nothing in its read-only folders (`inputs/`, the skills).
 */
const pathProperty = { type: "string", description: "A path in your folder, relative to it, with forward slashes." } as const;

export const boxToolDefinitions: readonly GtaToolDefinition[] = [
  {
    name: "box_list",
    description: "List the files and folders in a folder of yours (folders end with /). Without a path, your whole folder.",
    parameters: { type: "object", properties: { path: pathProperty }, additionalProperties: false },
  },
  {
    name: "box_read",
    description: "Read lines of a file in your folder, each prefixed with its line number. Without lines, the whole file.",
    parameters: {
      type: "object",
      properties: {
        path: pathProperty,
        from_line: { type: "integer", minimum: 1, description: "The first line, counting from 1." },
        to_line: { type: "integer", minimum: 1, description: "The last line, included." },
      },
      required: ["path"],
      additionalProperties: false,
    },
  },
  {
    name: "box_search",
    description: "Find the lines that contain a text, ignoring case, in every file of your folder or of one folder in it.",
    parameters: {
      type: "object",
      properties: { text: { type: "string", minLength: 1 }, path: pathProperty },
      required: ["text"],
      additionalProperties: false,
    },
  },
  {
    name: "box_write",
    description: "Write lines into a file in your folder: `append` adds them at its end, `replace_all` replaces the whole file (and makes it).",
    parameters: {
      type: "object",
      properties: {
        path: pathProperty,
        mode: { type: "string", enum: ["append", "replace_all"] },
        text: { type: "string", description: "The lines, separated by line breaks." },
      },
      required: ["path", "mode", "text"],
      additionalProperties: false,
    },
  },
  {
    name: "box_replace",
    description: "Replace one exact text in a file in your folder, such as one line, by another. The old text must occur exactly once.",
    parameters: {
      type: "object",
      properties: { path: pathProperty, old_text: { type: "string", minLength: 1 }, new_text: { type: "string" } },
      required: ["path", "old_text", "new_text"],
      additionalProperties: false,
    },
  },
];

const boxToolNames = new Set(boxToolDefinitions.map((tool) => tool.name));
/** The most characters one answer gives, so a large file is read in parts. */
const maximumAnswerCharacters = 100_000;
const maximumMatches = 200;

export function isBoxTool(name: string): boolean {
  return boxToolNames.has(name);
}

export interface BoxToolResult {
  readonly text: string;
  readonly isError: boolean;
}

class BoxToolError extends Error {}

/** Runs one box tool call; a wrong argument or path is an error the LLM can correct. */
export async function callBoxTool(box: OpenedBox, name: string, argumentsJson: Readonly<Record<string, unknown>>): Promise<BoxToolResult> {
  try {
    return { text: await runBoxTool(new BoxPaths(box), name, argumentsJson), isError: false };
  } catch (error) {
    if (error instanceof BoxToolError) return { text: error.message, isError: true };
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return { text: "There is no such file or folder in your folder.", isError: true };
    throw error;
  }
}

async function runBoxTool(paths: BoxPaths, name: string, argumentsJson: Readonly<Record<string, unknown>>): Promise<string> {
  switch (name) {
    case "box_list": {
      const folder = paths.inside(argumentsJson["path"] ?? ".");
      const entries = await fs.promises.readdir(folder, { recursive: true, withFileTypes: true });
      const listed = entries.map((entry) => paths.relative(path.join(entry.parentPath, entry.name)) + (entry.isDirectory() ? "/" : "")).sort();
      return listed.length === 0 ? "The folder is empty." : bounded(listed.join("\n"));
    }
    case "box_read": {
      const lines = splitLines(await fs.promises.readFile(paths.inside(argumentsJson["path"]), "utf8"));
      if (lines.length === 0) return "The file is empty.";
      const from = positive(argumentsJson["from_line"]) ?? 1;
      const to = Math.min(positive(argumentsJson["to_line"]) ?? lines.length, lines.length);
      return bounded(lines.slice(from - 1, to).map((line, index) => `${String(from + index)}: ${line}`).join("\n"));
    }
    case "box_search": {
      const text = argumentsJson["text"];
      if (typeof text !== "string" || text === "") throw new BoxToolError("Give the `text` to find.");
      const wanted = text.toLowerCase();
      const root = paths.inside(argumentsJson["path"] ?? ".");
      const files = (await fs.promises.readdir(root, { recursive: true, withFileTypes: true })).filter((entry) => entry.isFile());
      const matches: string[] = [];
      for (const file of files) {
        const filePath = path.join(file.parentPath, file.name);
        const lines = splitLines(await fs.promises.readFile(filePath, "utf8"));
        lines.forEach((line, index) => {
          if (matches.length < maximumMatches && line.toLowerCase().includes(wanted)) matches.push(`${paths.relative(filePath)}:${String(index + 1)}: ${line}`);
        });
      }
      if (matches.length === 0) return "No line contains this text.";
      return bounded(matches.join("\n") + (matches.length === maximumMatches ? `\n(the first ${String(maximumMatches)} lines; narrow the search)` : ""));
    }
    case "box_write": {
      const mode = argumentsJson["mode"];
      const text = argumentsJson["text"];
      if ((mode !== "append" && mode !== "replace_all") || typeof text !== "string") throw new BoxToolError("Give `mode` (append or replace_all) and `text`.");
      const file = paths.writable(argumentsJson["path"]);
      const current = mode === "append" ? await fs.promises.readFile(file, "utf8").catch(() => "") : "";
      const lines = text.endsWith("\n") || text === "" ? text : `${text}\n`;
      const separator = current !== "" && !current.endsWith("\n") ? "\n" : "";
      await fs.promises.mkdir(path.dirname(file), { recursive: true });
      await fs.promises.writeFile(file, `${current}${separator}${lines}`, "utf8");
      return "Written.";
    }
    case "box_replace": {
      const oldText = argumentsJson["old_text"];
      const newText = argumentsJson["new_text"];
      if (typeof oldText !== "string" || oldText === "" || typeof newText !== "string") throw new BoxToolError("Give `old_text` and `new_text`.");
      const file = paths.writable(argumentsJson["path"]);
      const current = await fs.promises.readFile(file, "utf8");
      const first = current.indexOf(oldText);
      if (first === -1) throw new BoxToolError("The old text is not in the file.");
      if (current.indexOf(oldText, first + oldText.length) !== -1) throw new BoxToolError("The old text occurs more than once: give more of it.");
      await fs.promises.writeFile(file, `${current.slice(0, first)}${newText}${current.slice(first + oldText.length)}`, "utf8");
      return "Replaced.";
    }
    default:
      throw new BoxToolError(`No box tool ${name}.`);
  }
}

/** Paths the LLM gives, resolved inside the box; links that lead outside count as outside. */
class BoxPaths {
  private readonly boundary: WorkspaceBoundary;
  private readonly readOnly: readonly WorkspaceBoundary[];

  constructor(private readonly box: OpenedBox) {
    this.boundary = new WorkspaceBoundary(box.folder);
    this.readOnly = box.readOnly.map((folder) => new WorkspaceBoundary(folder));
  }

  inside(given: unknown): string {
    if (typeof given !== "string" || given === "") throw new BoxToolError("Give a `path` in your folder.");
    const resolved = path.resolve(this.box.folder, given);
    if (!this.boundary.contains(resolved)) throw new BoxToolError("That path is outside your folder.");
    return resolved;
  }

  writable(given: unknown): string {
    const resolved = this.inside(given);
    if (this.readOnly.some((folder) => folder.contains(resolved))) throw new BoxToolError("That folder is read-only: write into work/ or the output file.");
    return resolved;
  }

  relative(location: string): string {
    return this.boundary.reportableLocation(location);
  }
}

function splitLines(text: string): string[] {
  return text === "" ? [] : text.replace(/\n$/, "").split("\n");
}

function bounded(text: string): string {
  return text.length <= maximumAnswerCharacters ? text : `${text.slice(0, maximumAnswerCharacters)}\n(cut at ${String(maximumAnswerCharacters)} characters; read a smaller part)`;
}

function positive(value: unknown): number | null {
  return typeof value === "number" && Number.isInteger(value) && value >= 1 ? value : null;
}
