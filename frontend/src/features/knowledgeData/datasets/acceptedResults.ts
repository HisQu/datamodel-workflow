import { getExtraction, listExtractions } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Extraction, ExtractionSummary } from "../../../api/knowledgeData/knowledgeDataDecoders";

export interface AcceptedChoice extends ExtractionSummary {
  readonly defaultIncluded: boolean;
  readonly replaces: readonly string[];
}

type LineageDetail = Pick<Extraction, "source" | "lineage" | "superseded">;

/** Use the server's accepted head, including when acceptance order differs from creation. */
export function acceptedChoices(summaries: readonly ExtractionSummary[], details: readonly LineageDetail[]): AcceptedChoice[] {
  return summaries.map((summary, index) => {
    const detail = details[index];
    const head = detail?.lineage.acceptedHead;
    return { ...summary, defaultIncluded: head === null || head === summary.source,
      replaces: [...new Set([...(detail?.superseded ?? []), ...details.filter((other) => other.source !== summary.source && other.lineage.acceptedHead === summary.source).map((other) => other.source)])] };
  });
}

export async function loadAcceptedChoices(projectId: string, signal: AbortSignal): Promise<AcceptedChoice[]> {
  const summaries = await listExtractions(projectId, "accepted", signal);
  const details: Extraction[] = [];
  for (let index = 0; index < summaries.length; index += 8) {
    signal.throwIfAborted();
    details.push(...await Promise.all(summaries.slice(index, index + 8).map((summary) => getExtraction(summary.source, signal))));
  }
  return acceptedChoices(summaries, details);
}
