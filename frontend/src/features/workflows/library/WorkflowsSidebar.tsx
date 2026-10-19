import { useTranslation } from "react-i18next";
import { useProjects } from "../../../projects/projectContext";
import ProcessLibrary from "./ProcessLibrary";

/** The Workflows section's sidebar: the process library, to switch between items. */
export default function WorkflowsSidebar() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return <p className="app-text-muted px-4 py-3 text-xs">{t("threads.list.chooseProject")}</p>;
  }
  return <ProcessLibrary projectId={projectId} compact={true} />;
}
