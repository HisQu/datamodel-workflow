import { useTranslation } from "react-i18next";
import { useProjects } from "../../../projects/projectContext";
import WorkflowLibrary from "./WorkflowLibrary";

/** The Workflows section's sidebar: the library, to switch between Workflows. */
export default function WorkflowsSidebar() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return <p className="app-text-muted px-4 py-3 text-xs">{t("threads.list.chooseProject")}</p>;
  }
  return <WorkflowLibrary projectId={projectId} compact={true} />;
}
