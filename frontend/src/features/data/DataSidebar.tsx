import { useTranslation } from "react-i18next";
import { useProjects } from "../../projects/projectContext";
import { DatasetList } from "./DataIndexPage";

/** The Data section's sidebar: the project's datasets. */
export default function DataSidebar() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return <p className="app-text-muted px-4 py-3 text-xs">{t("threads.list.chooseProject")}</p>;
  }
  return (
    <div>
      <p className="app-text-muted px-4 pt-3 text-xs font-semibold uppercase">{t("data.index.datasets")}</p>
      <DatasetList projectId={projectId} compact={true} />
    </div>
  );
}
