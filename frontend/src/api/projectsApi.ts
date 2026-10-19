import { enumMembers, type ApiSchema } from "./apiSchema";
import { jsonBody, requestJson } from "./http/httpClient";
import { readArray, readObject, readOneOf, readString, type JsonObject } from "./http/jsonDecoding";

/**
 * Projects (module A): the ones the user can see, one project with what the user may do in
 * it, and creating one (administrators). Corpora and all content belong to a project.
 */

export type ProjectAction = ApiSchema<"Action">;

export interface ProjectSummary {
  readonly projectId: string;
  readonly name: string;
}

export interface ProjectOverview {
  readonly project: ProjectSummary;
  /** The project actions the user may take, for showing or hiding controls (UX-12). */
  readonly permittedActions: ReadonlySet<ProjectAction>;
}

const PROJECT_ACTIONS = enumMembers<ProjectAction>({
  create_project: true,
  manage_accounts: true,
  read_project: true,
  comment: true,
  propose_change: true,
  manage_members: true,
  manage_curators: true,
  review_change: true,
});

export function listProjects(signal?: AbortSignal): Promise<readonly ProjectSummary[]> {
  return requestJson({
    method: "GET",
    path: "/projects",
    signal,
    decodeResponse: (body) => readArray(body, "projects", (item) => decodeProject(readObject(item, "project"))),
  });
}

export function readProject(projectId: string, signal?: AbortSignal): Promise<ProjectOverview> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}`,
    signal,
    decodeResponse: (body) => {
      const overview = readObject(body, "project overview");
      const actions = readArray(overview["permitted_actions"], "permitted actions", (action) =>
        readOneOf({ action }, "action", PROJECT_ACTIONS),
      );
      return { project: decodeProject(readObject(overview["project"], "project")), permittedActions: new Set(actions) };
    },
  });
}

export function createProject(name: string): Promise<ProjectSummary> {
  const body = { name } satisfies ApiSchema<"ProjectCreationBody">;
  return requestJson({
    method: "POST",
    path: "/projects",
    body: jsonBody(body),
    decodeResponse: (response) => decodeProject(readObject(response, "project")),
  });
}

function decodeProject(project: JsonObject): ProjectSummary {
  return { projectId: readString(project, "id"), name: readString(project, "name") };
}
