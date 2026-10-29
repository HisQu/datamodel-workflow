import { useTranslation } from "react-i18next";
import { useProjects } from "../../../projects/projectContext";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { Link } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import type { NewThreadStatus } from "../prepare";

/**
 * Why no Thread can start here, where New Thread would be (P-B, F107): the read-only DMW core
 * points to the projects, where work starts; a role without the start permission names who
 * can change that; a project that failed to load says so, with a retry.
 */
export default function NewThreadBlocked({ status }: { status: Extract<NewThreadStatus, "failed" | "coreReadOnly" | "notPermitted"> }) {
  const { t } = useTranslation();
  const projects = useProjects();
  if (status === "failed") {
    const chosen = projects.selectedProject;
    return chosen === null ? null : <LoadStatus state={chosen} loadingLabel={t("common.loading")} onRetry={projects.refreshSelectedProject} compact />;
  }
  return (
    <p className="app-text-muted text-xs">
      {t(`threads.start.${status}`)}
      {status === "coreReadOnly" ? (
        <>
          {" "}
          <Link to={appPaths.projects()} className="app-link underline">{t("threads.start.toProjects")}</Link>
        </>
      ) : null}
    </p>
  );
}
