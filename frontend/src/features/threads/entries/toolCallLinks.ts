import type { ToolCallPayload } from "../../../api/threads/liveMessages";
import { appPaths } from "../../../app/appPaths";

export interface ToolCallLink { readonly label: string; readonly href: string }

/** Recorded item keys link generically, independent of the tool name (web-app.md WA-4). */
export function toolCallLinks(payload: ToolCallPayload, threadId: string | undefined): readonly ToolCallLink[] {
  const links = new Map<string, ToolCallLink>();
  function visit(value: unknown): void {
    if (value === null || typeof value !== "object") return;
    for (const [key, child] of Object.entries(value)) {
      let link: ToolCallLink | null = null;
      if (key === "change_set_id" && typeof child === "string") link = { label: child, href: appPaths.review(child) };
      if (key === "output_entry" && threadId !== undefined && typeof child === "number" && Number.isSafeInteger(child) && child > 0) link = { label: `#${String(child)}`, href: appPaths.thread(threadId, child) };
      if (key === "memory_id" && typeof child === "string") link = { label: child, href: appPaths.memories() };
      if (link !== null) links.set(link.href + link.label, link);
      visit(child);
    }
  }
  visit(payload.arguments);
  visit(payload.result_summary);
  return [...links.values()];
}
