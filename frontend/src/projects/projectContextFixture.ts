import { createElement, type ReactNode } from "react";
import type { AccessDecisions } from "../api/access/decisions";
import { ProjectContext, ProjectListContext, type ProjectContextValue, type ProjectListValue } from "./projectContext";

/** For tests: the fictional project `projectId` chosen and loaded, where the user's decisions are `decisions`. */
export function chosenProject(projectId: string, decisions: AccessDecisions): ProjectContextValue {
  return {
    projects: { status: "loaded", value: [] },
    selectedProjectId: projectId,
    selectedProject: {
      status: "loaded",
      value: { project: { projectId, name: "Fictional project", installationOwned: false, basis: null }, decisions },
    },
    mayChoose: () => true,
    reloadProjects: () => undefined,
    refreshSelectedProject: () => undefined,
  };
}

/** For tests: `children` inside the chosen fictional project. */
export function inChosenProject(children: ReactNode, projectId: string, decisions: AccessDecisions): ReactNode {
  return inProjects(children, chosenProject(projectId, decisions));
}

/** For tests: `children` in a window that has no answer about any project yet, so nothing is believed refused. */
export function inNewWindow(children: ReactNode): ReactNode {
  const value: ProjectListValue = {
    projects: { status: "loading" },
    believed: () => null,
    readOverview: () => new Promise(() => undefined),
    projectVisited: () => undefined,
    mayChoose: () => true,
    reloadProjects: () => undefined,
    decisionsRevision: () => 0,
    decisionsChanged: () => undefined,
  };
  return createElement(ProjectListContext.Provider, { value }, children);
}

/** For tests: `children` where the projects are `projects`. */
export function inProjects(children: ReactNode, projects: ProjectContextValue): ReactNode {
  return createElement(ProjectContext.Provider, { value: projects }, children);
}
