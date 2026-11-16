import { createElement, type ReactNode } from "react";
import type { AccessDecisions } from "../api/access/decisions";
import { ProjectContext, type ProjectContextValue } from "./projectContext";

/** For tests: the fictional project `projectId` chosen and loaded, where the user's decisions are `decisions`. */
export function chosenProject(projectId: string, decisions: AccessDecisions): ProjectContextValue {
  return {
    projects: { status: "loaded", value: [] },
    selectedProjectId: projectId,
    selectedProject: { status: "loaded", value: { project: { projectId, name: "Fictional project", installationOwned: false, basis: null }, decisions } },
    selectProject: () => undefined,
    mayChoose: () => true,
    reloadProjects: () => undefined,
    refreshSelectedProject: () => undefined,
  };
}

/** For tests: `children` inside the chosen fictional project. */
export function inChosenProject(children: ReactNode, projectId: string, decisions: AccessDecisions): ReactNode {
  return inProjects(children, chosenProject(projectId, decisions));
}

/** For tests: `children` where the projects are `projects`. */
export function inProjects(children: ReactNode, projects: ProjectContextValue): ReactNode {
  return createElement(ProjectContext.Provider, { value: projects }, children);
}
