import { useTranslation } from "react-i18next";
import { useProjects } from "../../../projects/projectContext";
import WorkflowLibrary from "./WorkflowLibrary";

/** The Workflows section's sidebar beside a Workflow's pages: the project's Workflows, as the landing page lists them, which
 * has no sidebar (F36, SB-19, #275). */
export default function WorkflowsSidebar() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return <p className="app-text-muted px-4 py-3 text-xs">{t("projects.needed.title")}</p>;
  }
  return <WorkflowLibrary projectId={projectId} />;
}
