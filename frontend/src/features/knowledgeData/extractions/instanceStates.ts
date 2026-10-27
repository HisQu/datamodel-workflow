import { CURATION_STATES, type CurationState } from "../../../api/knowledgeData/knowledgeDataDecoders";

/** What the Instances tab lists: the results in one curation state, or all of them. */
export type InstanceStateFilter = CurationState | "all";

export const INSTANCE_STATE_FILTERS: readonly InstanceStateFilter[] = [...CURATION_STATES, "all"];

/** The curator's daily work comes first: the proposed results. */
export const DEFAULT_INSTANCE_STATE: InstanceStateFilter = "proposed";

/** The query parameter of the Instances tab that names its state filter (view state only, UX-1). */
export const INSTANCE_STATE_PARAMETER = "state";

/** The state filter an address names, or the default for no or an unknown value. */
export function instanceStateOfSearch(search: string): InstanceStateFilter {
  const named = new URLSearchParams(search).get(INSTANCE_STATE_PARAMETER);
  return INSTANCE_STATE_FILTERS.find((state) => state === named) ?? DEFAULT_INSTANCE_STATE;
}
