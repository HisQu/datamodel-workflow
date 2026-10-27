import { useOutletContext } from "react-router";
import type { ContentVersion } from "../../../api/content/workflowsApi";
import type { LoadState } from "../../../shared/loading/useLoad";

/** What the Data model page hands its tabs: the chosen project and the model versions its
 * header loaded for the version picker, so Model and Checks resolve the same version. */
export interface DataModelContext {
  readonly projectId: string;
  /** The project's model versions, newest first. */
  readonly versions: LoadState<readonly ContentVersion[]>;
  readonly reloadVersions: () => void;
  /** The commit the address names; `null`: the latest. */
  readonly chosenVersion: string | null;
}

export function useDataModel(): DataModelContext {
  return useOutletContext<DataModelContext>();
}
