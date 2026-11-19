import { useTranslation } from "react-i18next";
import { WorkspaceLink } from "../shell/workspace";
import { appPaths } from "../shared/routing/appPaths";
import StatusMessage from "../ui/feedback/StatusMessage";

/**
 * A tab whose project the person can't open (anymore): deleted, or their access ended
 * (Q-37). The tab stays and says so in place, and where to ask (P-B); the projects list
 * opens another.
 */
export default function ProjectOutOfReach() {
  const { t } = useTranslation();
  return (
    <div className="max-w-lg p-4">
      <StatusMessage tone="warning" title={t("projects.outOfReach.title")}>
        <p>{t("projects.outOfReach.text")}</p>
        <WorkspaceLink route={appPaths.projects()} className="app-link underline">{t("projects.outOfReach.action")}</WorkspaceLink>
      </StatusMessage>
    </div>
  );
}
