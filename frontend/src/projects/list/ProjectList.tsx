import { Cog6ToothIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import type { ProjectSummary } from "../../api/projectsApi";
import { appPaths, placeAddress } from "../../shared/routing/appPaths";
import { WorkspaceLink } from "../../shell/workspace";
import Chip from "../../ui/feedback/Chip";
import { classNames } from "../../ui/styles/classNames";
import { readLastProject } from "../lastProject";
import { useProjects } from "../projectContext";
import ProjectBasis from "./ProjectBasis";

/**
 * The projects as a list to choose from (WA-5): each with its basis (F63) and its settings;
 * "Current" marks the project last worked in, and the DMW core is greyed out for anyone but
 * an administrator (F62). All projects opens the chosen one; an address without a project
 * opens there (Q-37).
 */
export default function ProjectList({
  projects,
  onChoose,
  actionLabel,
}: {
  projects: readonly ProjectSummary[];
  onChoose: (projectId: string) => void;
  /** What choosing a row does there, such as "Copy to …"; none: it opens the project. */ actionLabel?: (
    project: ProjectSummary,
  ) => string;
}) {
  const { t } = useTranslation();
  const { mayChoose } = useProjects();
  const lastProject = readLastProject();
  return (
    <ul className="space-y-1">
      {projects.map((project) => {
        const chosen = project.projectId === lastProject;
        const choosable = mayChoose(project);
        return (
          <li
            key={project.projectId}
            className={classNames("flex items-center gap-1", project.installationOwned && "opacity-60")}
          >
            <button
              type="button"
              className={classNames(
                "app-nav-item flex min-w-0 flex-1 items-center gap-2 px-3 py-2 text-left text-sm font-semibold disabled:cursor-not-allowed",
                chosen && "app-nav-item-active",
              )}
              aria-pressed={chosen}
              disabled={!choosable}
              onClick={() => {
                onChoose(project.projectId);
              }}
            >
              <span className="truncate">{project.name}</span>
              <ProjectBasis project={project} />
              {chosen ? <Chip className="ml-auto shrink-0 font-normal">{t("projects.chosen")}</Chip> : null}
              {actionLabel === undefined ? null : (
                <span className="app-link ml-auto shrink-0 text-xs font-normal">{actionLabel(project)}</span>
              )}
            </button>
            {choosable ? (
              <WorkspaceLink
                route={placeAddress(project.projectId, appPaths.projectSettings())}
                className="app-nav-item shrink-0 p-2"
                aria-label={t("projects.menu.settingsOf", { project: project.name })}
                title={t("projects.menu.settingsOf", { project: project.name })}
              >
                <Cog6ToothIcon className="h-4 w-4" aria-hidden="true" />
              </WorkspaceLink>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}
