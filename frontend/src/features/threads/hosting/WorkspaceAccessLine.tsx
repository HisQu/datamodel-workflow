import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import { useThreadContext } from "../page/threadPageContext";
import { allows } from "../page/viewerActions";
import AttachConnectorDialog from "./AttachConnectorDialog";
import { opensWorkspaceToTools } from "./routeChoices";

const NO_PCS: readonly ListedConnector[] = [];

/**
 * Before a step asks for a file in the host's workspace (Q-81; Sol audit at 18dcf7e58, item 4): where the Run's
 * permission profile on its PC doesn't open the workspace to tools, the step says so first, with the hosting line's own
 * Change, as a failed step's line offers it. The path typed meanwhile stays. Only the host, whose PC it is, is shown it;
 * the server refuses the path for anyone all the same.
 */
export default function WorkspaceAccessLine() {
  const { t } = useTranslation();
  const { overview } = useThreadContext();
  const connectorId = overview.attachedConnector;
  const mayChange = connectorId !== null && allows(overview.viewer, "attach");
  const load = useCallback((signal: AbortSignal) => (mayChange ? listConnectors(signal) : Promise.resolve(NO_PCS)), [mayChange]);
  const { state } = useLoad(load);
  const [changing, setChanging] = useState(false);
  if (state.status !== "loaded") return null;
  const pc = state.value.find((listed) => listed.connectorId === connectorId);
  const profile = pc?.status.permissionProfiles.find((listed) => listed.name === overview.settings.permission_profile);
  if (pc === undefined || profile === undefined || opensWorkspaceToTools(profile)) return null;
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
      <span className="app-status-text-warning">{t("threads.humanStep.workspaceClosed", { pc: pc.name })}</span>
      <AppButton variant="secondary" size="xs" onClick={() => { setChanging(true); }}>{t("threads.header.change")}</AppButton>
      {changing ? <AttachConnectorDialog onClose={() => { setChanging(false); }} /> : null}
    </div>
  );
}
