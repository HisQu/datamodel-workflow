import fs from "node:fs";

import type { GtaToolDefinition } from "../../gta/gtaContract.js";
import type { OpenedDraft } from "../../workspaces/stepDrafts.js";

/**
 * An API-key route's file tools, on the step's draft file only (threads.md T-3b). There the
 * connector is the agent's harness, so it gives the LLM what an agent's own file tools give:
 * read lines, write lines, replace one exact text. They reach no other file.
 */
export const draftToolDefinitions: readonly GtaToolDefinition[] = [
  {
    name: "draft_read",
    description: "Read lines of your draft file, each prefixed with its line number. Without arguments, the whole file.",
    parameters: {
      type: "object",
      properties: {
        from_line: { type: "integer", minimum: 1, description: "The first line, counting from 1." },
        to_line: { type: "integer", minimum: 1, description: "The last line, included." },
      },
      additionalProperties: false,
    },
  },
  {
    name: "draft_write",
    description: "Write lines into your draft file: `append` adds them at its end, `replace_all` replaces the whole file.",
    parameters: {
      type: "object",
      properties: {
        mode: { type: "string", enum: ["append", "replace_all"] },
        text: { type: "string", description: "The lines, separated by line breaks." },
      },
      required: ["mode", "text"],
      additionalProperties: false,
    },
  },
  {
    name: "draft_replace",
    description: "Replace one exact text in your draft file, such as one line, by another. The old text must occur exactly once.",
    parameters: {
      type: "object",
      properties: {
        old_text: { type: "string", minLength: 1 },
        new_text: { type: "string" },
      },
      required: ["old_text", "new_text"],
      additionalProperties: false,
    },
  },
];

const draftToolNames = new Set(draftToolDefinitions.map((tool) => tool.name));

export function isDraftTool(name: string): boolean {
  return draftToolNames.has(name);
}

export interface DraftToolResult {
  readonly text: string;
  readonly isError: boolean;
}

/** Runs one draft tool call on the draft's file; a wrong argument is an error the LLM can correct. */
export async function callDraftTool(draft: OpenedDraft, name: string, argumentsJson: Readonly<Record<string, unknown>>): Promise<DraftToolResult> {
  const current = await fs.promises.readFile(draft.file, "utf8").catch(() => "");
  switch (name) {
    case "draft_read": {
      const lines = current === "" ? [] : current.replace(/\n$/, "").split("\n");
      const from = positive(argumentsJson["from_line"]) ?? 1;
      const to = Math.min(positive(argumentsJson["to_line"]) ?? lines.length, lines.length);
      if (lines.length === 0) return { text: "The draft file is empty.", isError: false };
      return { text: lines.slice(from - 1, to).map((line, index) => `${from + index}: ${line}`).join("\n"), isError: false };
    }
    case "draft_write": {
      const mode = argumentsJson["mode"];
      const text = argumentsJson["text"];
      if ((mode !== "append" && mode !== "replace_all") || typeof text !== "string") return { text: "Give `mode` (append or replace_all) and `text`.", isError: true };
      const lines = text.endsWith("\n") || text === "" ? text : `${text}\n`;
      const separator = mode === "append" && current !== "" && !current.endsWith("\n") ? "\n" : "";
      await fs.promises.writeFile(draft.file, mode === "append" ? `${current}${separator}${lines}` : lines, "utf8");
      return { text: "Written.", isError: false };
    }
    case "draft_replace": {
      const oldText = argumentsJson["old_text"];
      const newText = argumentsJson["new_text"];
      if (typeof oldText !== "string" || oldText === "" || typeof newText !== "string") return { text: "Give `old_text` and `new_text`.", isError: true };
      const first = current.indexOf(oldText);
      if (first === -1) return { text: "The old text is not in the draft file.", isError: true };
      if (current.indexOf(oldText, first + oldText.length) !== -1) return { text: "The old text occurs more than once: give more of it.", isError: true };
      await fs.promises.writeFile(draft.file, `${current.slice(0, first)}${newText}${current.slice(first + oldText.length)}`, "utf8");
      return { text: "Replaced.", isError: false };
    }
    default:
      return { text: `No draft tool ${name}.`, isError: true };
  }
}

function positive(value: unknown): number | null {
  return typeof value === "number" && Number.isInteger(value) && value >= 1 ? value : null;
}
