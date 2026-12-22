import { UserPlusIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { appPaths, placeAddress } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import SidebarInboxCard from "../../../ui/layout/SidebarInboxCard";
import { useRequestsWaiting } from "./requestsWaiting";

/**
 * Where requests the person may grant wait, at the top of the Runs sidebar beside the host offers (PRV-180, F133):
 * each project's opens its Access page, the installation's Administration › Accounts, where `RequestsToDecide`
 * lists them. Nothing shows while none waits.
 */
export default function RequestsWaitingCard() {
  const { t } = useTranslation();
  const scopes = useRequestsWaiting();
  if (scopes.length === 0) return null;
  return (
    <SidebarInboxCard title={t("access.requests.title")} icon={UserPlusIcon}>
      {scopes.map((scope) => (
        <li key={scope.projectId ?? "installation"} className="text-xs">
          {scope.projectId === null ? (
            <WorkspaceLink route={appPaths.administrationAccounts()} className="app-action-link block">
              {t("access.requests.forInstallation", { count: scope.waiting })}
            </WorkspaceLink>
          ) : (
            <WorkspaceLink
              route={placeAddress(scope.projectId, appPaths.projectSettingsAccess())}
              className="app-action-link block"
            >
              {t("access.requests.inProject", { count: scope.waiting, project: scope.projectName })}
            </WorkspaceLink>
          )}
        </li>
      ))}
    </SidebarInboxCard>
  );
}
