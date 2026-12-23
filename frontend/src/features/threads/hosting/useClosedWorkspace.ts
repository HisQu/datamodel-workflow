import { useCallback } from "react";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { useThreadContext } from "../page/threadPageContext";
import { allows } from "../page/viewerActions";
import { opensWorkspaceToTools } from "./routeChoices";

const NO_PCS: readonly ListedConnector[] = [];

/**
 * Whether a step that asks for a file in the host's workspace can be answered (Q-81; Sol audit at 18dcf7e58, item 4):
 * the name of the Run's PC where its permission profile there doesn't open the workspace to tools, or is no longer listed;
 * `null` where it does, for anyone but the host (whose PC it is), and while `asked` is false. The server refuses the path
 * all the same.
 */
export function useClosedWorkspace(asked: boolean): string | null {
  const { overview } = useThreadContext();
  const connectorId = overview.attachedConnector;
  const mayChange = asked && connectorId !== null && allows(overview.viewer, "attach");
  const load = useCallback(
    (signal: AbortSignal) => (mayChange ? listConnectors(signal) : Promise.resolve(NO_PCS)),
    [mayChange],
  );
  const { state } = useLoad(load);
  if (state.status !== "loaded") return null;
  const pc = state.value.find((listed) => listed.connectorId === connectorId);
  if (pc === undefined) return null;
  const profile = pc.status.permissionProfiles.find((listed) => listed.name === overview.settings.permission_profile);
  return opensWorkspaceToTools(profile) ? null : pc.name;
}
