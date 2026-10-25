import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router";
import { appPaths } from "../../shared/routing/appPaths";
import { useProjects } from "../../projects/projectContext";
import ProjectMemories from "./ProjectMemories";
import { memoryViewOfSearch } from "./memoryViews";

/**
 * `/memories`: the catalogue of the chosen project (memory.md MEM-7, MEM-B6): notes and exact
 * Thread passages that people and agents kept, what waits for a person, what has gone
 * unused, and what agents may save here.
 */
export default function MemoriesPage() {
  const { t } = useTranslation();
  const { search } = useLocation();
  const projects = useProjects();
  const projectId = projects.selectedProjectId;
  const view = memoryViewOfSearch(search);

  return (
    <div className="mx-auto max-w-4xl space-y-4 py-4">
      <header className="space-y-1">
        <h2 className="app-title text-xl font-bold">{t("memories.title")}</h2>
        <p className="app-text-muted max-w-prose text-sm">{t("memories.explanation")}</p>
      </header>
      {projectId === null ? (
        <Link to={appPaths.projects()} className="app-link text-sm underline">{t("threads.list.chooseProject")}</Link>
      ) : (
        <ProjectMemories key={`${projectId}:${view}`} projectId={projectId} initialView={view} />
      )}
    </div>
  );
}
