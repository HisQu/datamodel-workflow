import type { ToolConsentRequest } from "./consentStore.js";
import type { ToolDetails } from "./toolDetails.js";

/** One labelled line of what the owner sees, the same in the terminal and on the page. */
export type DetailRow = readonly [label: string, value: string];

/** How many people other than the author approved the version's review. */
export function independentReviewerCount(tool: ToolDetails): number {
  return new Set(tool.reviewers.filter((reviewer) => reviewer !== tool.author)).size;
}

/**
 * Who vouches for the version, in one sentence; `thin` when nobody besides its author
 * reviewed it, or the server did not say.
 */
export function vouchOf(tool: ToolDetails): { readonly text: string; readonly thin: boolean } {
  if (!tool.provenance_known) return { text: "The server did not say who wrote or reviewed it.", thin: true };
  const author = tool.author ?? "an author not recorded in this project";
  if (tool.reviewers.length === 0) {
    return { text: `Written by ${author}. This project records no review for this version (it may have been imported with a seed).`, thin: true };
  }
  const reviewed = independentReviewerCount(tool) === 0 ? "reviewed only by its author" : `reviewed by ${listed(tool.reviewers)}`;
  return { text: `Written by ${author}, ${reviewed}.`, thin: independentReviewerCount(tool) === 0 };
}

/** What the version is, installs, uses and reads. */
export function toolRows(tool: ToolDetails): DetailRow[] {
  const runtime = tool.runtime === "python" ? `Python ${tool.requires_python ?? ""}`.trim() : tool.runtime === "node" ? "Node" : tool.runtime;
  const dependencies = tool.dependencies.length > 0 ? tool.dependencies.join(", ") : tool.runtime === "node" ? "none (Node's built-in modules only)" : "none";
  const modelUse = tool.model_use === "none"
    ? "none"
    : `${tool.model_use === "local_embedding" ? "a local embedding model" : "an embedding model over an API"}${tool.model === null ? "" : `, ${tool.model}`}`;
  const limits = tool.limits === null
    ? "the server's defaults"
    : `${String(tool.limits.timeout_seconds)} s, ${String(tool.limits.memory_megabytes)} MB memory, ${String(tool.limits.output_megabytes)} MB output`;
  const reads = [
    ...(tool.input_kinds.length > 0 ? [`its inputs (${tool.input_kinds.join(", ")})`] : []),
    ...tool.workspace_files.map((file) => `the workspace file ${file}`),
    ...(tool.reads_sources ? ["the project's source documents, through the DMW server"] : []),
  ];
  return [
    ["Version", tool.tool_ref],
    ["Runtime", runtime],
    ["Dependencies", dependencies],
    ["Embedding model", modelUse],
    ["Reads", reads.length === 0 ? "nothing but its parameters" : listed(reads)],
    ["Limits", limits],
  ];
}

/** Where a waiting version was asked for. */
export function requestRows(request: ToolConsentRequest): DetailRow[] {
  return [
    ["Library", request.library === null ? "none (the project's own tool)" : `${request.library.name}, version ${request.library.version}`],
    ["Project", request.project_id],
    ["Asked", `${request.requested_at}, for Thread ${request.thread_id}`],
  ];
}

function listed(items: readonly string[]): string {
  return items.length <= 1 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items[items.length - 1] ?? ""}`;
}
