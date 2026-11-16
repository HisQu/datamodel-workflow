import { listDatasets } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Dataset } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { getResearchSpaceProject } from "../../../api/knowledgeData/releasesApi";
import type { ResearchSpaceProject } from "../../../api/knowledgeData/releaseDecoders";
import { listDataModelChanges, type DataModelChange } from "../../ontology/modelVersions";
import { loadAcceptedChoices, type AcceptedChoice } from "../datasets/acceptedResults";
import type { ResultOrigin } from "../datasets/resultOrigin";

/** What the release steps' forms offer (K-12): the content versions that changed the data model, accepted results, the last release and ResearchSpace. */
export interface ReleaseContext {
  /** Only the content versions that changed the data model, newest first (Johannes, 12 Nov 11:42). */
  readonly versions: readonly DataModelChange[];
  readonly choices: readonly AcceptedChoice[];
  /** Who made and accepted each result, by its source. */
  readonly origins: ReadonlyMap<string, ResultOrigin>;
  /** The release series a new release continues: the dataset changed most recently. */
  readonly series: Dataset | null;
  readonly researchSpace: ResearchSpaceProject;
}

export async function loadReleaseContext(projectId: string, signal: AbortSignal): Promise<ReleaseContext> {
  const [versions, { choices, origins }, datasets, researchSpace] = await Promise.all([
    listDataModelChanges(projectId, signal),
    loadAcceptedChoices(projectId, signal),
    listDatasets(projectId, signal),
    getResearchSpaceProject(projectId, signal),
  ]);
  return { versions, choices, origins, series: datasets[0] ?? null, researchSpace };
}
