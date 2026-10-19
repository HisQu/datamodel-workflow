import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../../app/appPaths";
import { useProjects } from "../../../projects/projectContext";
import WorkflowLibrary from "./WorkflowLibrary";

/** `/workflows`: the Workflow library of the chosen project. */
export default function WorkflowsIndexPage() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      <h2 className="app-title text-xl font-bold">{t("sections.workflows")}</h2>
      <p className="app-text-muted max-w-2xl text-sm">{t("workflows.library.intro")}</p>
      {projectId === null ? (
        <Link to={appPaths.projects()} className="app-link text-sm underline">{t("threads.list.chooseProject")}</Link>
      ) : (
        <WorkflowLibrary projectId={projectId} />
      )}
    </div>
  );
}
