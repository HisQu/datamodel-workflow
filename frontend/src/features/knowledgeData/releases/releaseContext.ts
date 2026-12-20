import { listDatasets, listExtractions } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Dataset } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { getResearchSpaceProject } from "../../../api/knowledgeData/releasesApi";
import type { ResearchSpaceProject } from "../../../api/knowledgeData/releaseDecoders";
import { listDataModelChanges, listModelVersions, type DataModelChange } from "../../ontology/modelVersions";
import { loadAcceptedChoices, type AcceptedChoice } from "../datasets/acceptedResults";
import type { ResultSummary } from "../datasets/resultSummary";

/** What the release steps' forms offer (K-12): the content versions that changed the data model, accepted results, the last release and ResearchSpace. */
export interface ReleaseContext {
  /** Only the content versions that changed the data model, newest first (Johannes, 12 Nov 11:42). */
  readonly versions: readonly DataModelChange[];
  /** The current content version's commit, the Data model page's "Latest"; `null` without content. */
  readonly current: string | null;
  readonly choices: readonly AcceptedChoice[];
  /** What each result is, by its source. */
  readonly summaries: ReadonlyMap<string, ResultSummary>;
  /** The release series a new release continues: the dataset changed most recently. */
  readonly series: Dataset | null;
  readonly researchSpace: ResearchSpaceProject;
}

export async function loadReleaseContext(projectId: string, signal: AbortSignal): Promise<ReleaseContext> {
  const [versions, contentVersions, { choices, summaries }, datasets, researchSpace] = await Promise.all([
    listDataModelChanges(projectId, signal),
    listModelVersions(projectId, signal),
    loadAcceptedChoices(projectId, signal),
    listDatasets(projectId, signal),
    getResearchSpaceProject(projectId, signal),
  ]);
  return {
    versions,
    current: contentVersions[0]?.commit ?? null,
    choices,
    summaries,
    series: datasets[0] ?? null,
    researchSpace,
  };
}

/** How the chosen content version's data model relates to the current content version's. */
export type DataModelRelation = "current" | "sameDataModel" | "earlierDataModel";

/** `versions` newest first, as listed; `null` while either is unknown. Pure. */
export function dataModelRelation(
  versions: readonly DataModelChange[],
  chosen: string | null,
  current: string | null,
): DataModelRelation | null {
  if (chosen === null || current === null) return null;
  if (chosen === current) return "current";
  return versions[0]?.commit === chosen ? "sameDataModel" : "earlierDataModel";
}

/** Why no release can start yet: a release is checked against a data model and holds accepted results (`ReleaseRequestValue`). */
export type ReleaseBlocker = "noDataModel" | "noAccepted";

/** How often an unavailable release button looks again whether a release can start. */
export const RELEASE_RECHECK_MILLISECONDS = 10_000;

/** `null` when a release can start. Pure. */
export function releaseBlocker(dataModelChanges: number, acceptedResults: number): ReleaseBlocker | null {
  if (dataModelChanges === 0) return "noDataModel";
  return acceptedResults === 0 ? "noAccepted" : null;
}

/** Why the project can't release yet, or `null`, also when it couldn't be read: the release's
 * preparation then says what went wrong, so the button never blocks on a failed hint. */
export async function loadReleaseBlocker(projectId: string, signal: AbortSignal): Promise<ReleaseBlocker | null> {
  try {
    const [changes, accepted] = await Promise.all([
      listDataModelChanges(projectId, signal),
      listExtractions(projectId, "accepted", signal),
    ]);
    return releaseBlocker(changes.length, accepted.length);
  } catch {
    return null;
  }
}
