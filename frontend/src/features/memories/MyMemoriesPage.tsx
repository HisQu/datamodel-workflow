import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../shared/routing/appPaths";
import { useProjects } from "../../projects/projectContext";
import ProjectMemories from "./ProjectMemories";

/**
 * `/profile/memories`: the memories only the signed-in user may read, in the chosen project:
 * what they kept for themselves and what their agents saved for them (memory.md MEM-7,
 * personal scope). Shared memories are on the Memories page.
 */
export default function MyMemoriesPage() {
  const { t } = useTranslation();
  const projects = useProjects();
  const projectId = projects.selectedProjectId;
  const projectName = projects.selectedProject?.status === "loaded" ? projects.selectedProject.value.project.name : null;

  return (
    <div className="w-full max-w-3xl space-y-4">
      <header className="space-y-1">
        <h1 className="app-title text-xl font-semibold">{t("memories.mine.title")}</h1>
        <p className="app-text-muted max-w-prose text-sm">
          {projectName === null ? t("memories.mine.explanation") : t("memories.mine.explanationInProject", { project: projectName })}
        </p>
        <Link to={appPaths.memories()} className="app-action-link inline-block text-sm font-semibold">{t("memories.mine.sharedLink")}</Link>
      </header>
      {projectId === null ? (
        <Link to={appPaths.projects()} className="app-link text-sm underline">{t("threads.list.chooseProject")}</Link>
      ) : (
        <ProjectMemories key={projectId} projectId={projectId} onlyScope="personal" />
      )}
    </div>
  );
}
