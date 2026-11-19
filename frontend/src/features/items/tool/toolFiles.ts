import type { ToolRuntime } from "../../../api/content/authoring/processContentDecoders";
import type { SourceLanguage } from "../../../ui/content/source/sourceLanguage";

/** The language a tool's code is written in, by the runtime that runs it (tools.py `ToolRuntime`). */
export function toolLanguage(runtime: ToolRuntime): SourceLanguage {
  return runtime === "python" ? "python" : "javascript";
}

/** The name a downloaded tool file gets: the tool's name with its runtime's suffix (`.py`, `.mjs`). */
export function toolFileName(name: string, runtime: ToolRuntime): string {
  return `${name}${runtime === "python" ? ".py" : ".mjs"}`;
}
