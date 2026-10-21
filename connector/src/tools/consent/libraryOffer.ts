import type { ToolTurnStart } from "../../protocol/messages.js";
import { matchesGitBlobId } from "../gitBlobId.js";
import type { LibraryOffer } from "./consentStore.js";
import { toolDetailsOfFile, type ToolDetails } from "./toolDetails.js";

/**
 * The library version a turn's tool came from, as one decision for the owner (connector.md
 * TA-2), or `null`: then the tool is asked on its own. Each file must match its blob ID and
 * its version reference, and its header must read, so the details shown come from the
 * exact bytes that would run; the turn's own tool must be among them.
 */
export function libraryOfferOf(turn: ToolTurnStart, offeredAt: Date): LibraryOffer | null {
  const library = turn.library ?? null;
  if (library === null) return null;
  const tools: ToolDetails[] = [];
  for (const { tool, provenance } of library.tools) {
    if (!tool.ref.endsWith(`@${tool.blob_id}`) || !matchesGitBlobId(tool.text, tool.blob_id)) return null;
    const details = toolDetailsOfFile(tool.ref, tool.text, provenance);
    if (details === null) return null;
    tools.push(details);
  }
  if (!tools.some((tool) => tool.tool_ref === turn.tool.tool.ref)) return null;
  return { project_id: library.project_id, name: library.name, version: library.version, offered_at: offeredAt.toISOString(), tools };
}
