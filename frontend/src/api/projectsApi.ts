import { ACCOUNT_STATES, ACCOUNT_WAITS, type AccountState, type AccountWait } from "./accountsApi";
import { enumMembers, type ApiSchema } from "./apiSchema";
import { jsonBody, requestJson, requestWithoutContent } from "./http/httpClient";
import { readStringList } from "./content/contentDecoders";
import { readArray, readBoolean, readInteger, readNullableString, readObject, readOneOf, readString, type JsonObject } from "./http/jsonDecoding";
import { readPermittedActions, type PermittedAction } from "./permittedActions";

/**
 * Projects (module A): the ones the user can see, one project with what the user may do in
 * it, and creating one (where the session permits `create_project`). Corpora and all content
 * belong to a project.
 */

export interface ProjectSummary {
  readonly projectId: string;
  readonly name: string;
  /** The installation's own project "DMW": the read-only core every project inherits as its
   * DMW basis (ADR-0037 D5, F62). */
  readonly installationOwned: boolean;
  /** The DMW basis it inherits, as its pins say (F63, H-09); `null` for the DMW project, a
   * project that pins none, and outside the projects list. */
  readonly basis: ProjectBasis | null;
}

export interface ProjectBasis {
  /** The pinned DMW library version, `<collection id>@<commit>`. */
  readonly libraryVersion: string;
  /** The DMW process ontology release it holds, such as `1.0.0`; `null` for an older version. */
  readonly release: string | null;
  /** The change set that offers the newer DMW library, if one waits. */
  readonly updateChangeSetId: string | null;
}

export interface ProjectOverview {
  readonly project: ProjectSummary;
  /** The project actions the user may take, for showing or hiding controls (UX-12). */
  readonly permittedActions: ReadonlySet<PermittedAction>;
}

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
      return {
        project: decodeProject(readObject(overview["project"], "project")),
        permittedActions: readPermittedActions(overview["permitted_actions"]),
      };
    },
  });
}

/** A new project; it starts pinning the DMW library, with its starters (ADR-0037 D2). */
export function createProject(name: string): Promise<ProjectSummary> {
  const body = { name, start_with_dmw_library: true } satisfies ApiSchema<"ProjectCreationBody">;
  return requestJson({
    method: "POST",
    path: "/projects",
    body: jsonBody(body),
    decodeResponse: (response) => decodeProject(readObject(response, "project")),
  });
}

function decodeProject(project: JsonObject): ProjectSummary {
  const basis = project["basis"];
  return {
    projectId: readString(project, "id"),
    name: readString(project, "name"),
    installationOwned: readBoolean(project, "installation_owned"),
    basis: basis === null || basis === undefined ? null : decodeBasis(readObject(basis, "project basis")),
  };
}

function decodeBasis(basis: JsonObject): ProjectBasis {
  return {
    libraryVersion: readString(basis, "library_version"),
    release: readNullableString(basis, "release"),
    updateChangeSetId: readNullableString(basis, "update_change_set_id"),
  };
}

export type ProjectRole = ApiSchema<"ProjectRole">;

export const PROJECT_ROLES = enumMembers<ProjectRole>({ reader: true, contributor: true, project_administrator: true });

/** A member of a project, as the Thread views name authors, hosts and mention targets. */
export interface ProjectMember {
  readonly userId: string;
  readonly displayName: string;
  readonly email: string;
  readonly role: ProjectRole;
  /** The project's only project administrator: they can't leave or take another role yet (F12). */
  readonly lastProjectAdministrator: boolean;
}

/** A group that gives a person a role or curation in the project. */
export interface AccessSource {
  readonly groupId: string;
  readonly name: string;
  /** `null`: the group only curates here. */
  readonly role: ProjectRole | null;
  readonly curatedKinds: readonly string[];
}

/**
 * Someone with a role in the project, by their own membership or a group's, as the server
 * answers it (F133): what they hold, from where, and what they may do. Nothing is worked
 * out in the browser.
 */
export interface PersonAccess {
  readonly userId: string;
  readonly displayName: string;
  readonly email: string;
  /** The strongest of their own role and their groups'. */
  readonly role: ProjectRole;
  /** `null`: only groups give them access. */
  readonly ownRole: ProjectRole | null;
  readonly sources: readonly AccessSource[];
  /** The kinds they curate, their own and their groups'. */
  readonly curatedKinds: readonly string[];
  readonly singleItemCurations: number;
  readonly lastProjectAdministrator: boolean;
  /** Anything but active: they keep their access and may do nothing (no actions). */
  readonly accountState: AccountState;
  /** What a pending account waits for, as the server says; `null` for the others. */
  readonly waitsFor: AccountWait | null;
  readonly actions: ReadonlySet<PermittedAction>;
}

export function listPeopleWithAccess(projectId: string, signal?: AbortSignal): Promise<readonly PersonAccess[]> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/access`,
    signal,
    decodeResponse: (body) => readArray(body, "people with access", (item) => decodePersonAccess(readObject(item, "person"))),
  });
}

function decodePersonAccess(person: JsonObject): PersonAccess {
  const user = readObject(person["user"], "person user");
  const ownRole = person["own_role"];
  return {
    userId: readString(user, "id"),
    displayName: readString(user, "display_name"),
    email: readString(user, "email"),
    role: readOneOf(person, "role", PROJECT_ROLES),
    ownRole: ownRole === null ? null : readOneOf(person, "own_role", PROJECT_ROLES),
    sources: readArray(person["sources"], "access sources", (item) => {
      const source = readObject(item, "access source");
      return {
        groupId: readString(source, "group_id"),
        name: readString(source, "name"),
        role: source["role"] === null ? null : readOneOf(source, "role", PROJECT_ROLES),
        curatedKinds: readStringList(source, "curated_kinds"),
      };
    }),
    curatedKinds: readStringList(person, "curated_kinds"),
    singleItemCurations: readInteger(person, "single_item_curations"),
    lastProjectAdministrator: readBoolean(person, "last_project_administrator"),
    accountState: readOneOf(person, "account_state", ACCOUNT_STATES),
    waitsFor: person["waits_for"] === null ? null : readOneOf(person, "waits_for", ACCOUNT_WAITS),
    actions: readPermittedActions(person["actions"]),
  };
}

/** An account to add (F15): its name and a masked email, never the address itself. */
export interface AccountSuggestion {
  readonly userId: string;
  readonly displayName: string;
  readonly emailHint: string;
}

export const PROJECT_ROLE_CHOICES: readonly ProjectRole[] = ["reader", "contributor", "project_administrator"];

export function listProjectMembers(projectId: string, signal?: AbortSignal): Promise<readonly ProjectMember[]> {
  return requestJson({
    method: "GET",
    path: membersPath(projectId),
    signal,
    decodeResponse: (body) => readArray(body, "members", decodeMember),
  });
}

/**
 * Accounts not in the project yet that match what was typed (those who may manage members,
 * F15). The server decides how much typing is enough; until then it suggests nobody.
 */
export function suggestMembers(projectId: string, query: string, signal?: AbortSignal): Promise<readonly AccountSuggestion[]> {
  const body = { query } satisfies ApiSchema<"MemberSuggestionQueryBody">;
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}/member-suggestions`,
    body: jsonBody(body),
    signal,
    decodeResponse: (response) => readArray(response, "suggestions", (item) => {
      const suggestion = readObject(item, "suggestion");
      return { userId: readString(suggestion, "user_id"), displayName: readString(suggestion, "display_name"), emailHint: readString(suggestion, "email_hint") };
    }),
  });
}

/** Adds an existing account, found through `suggestMembers` (project administrators, F-11). */
export function addProjectMember(projectId: string, userId: string, role: ProjectRole): Promise<ProjectMember> {
  const body = { user_id: userId, role } satisfies ApiSchema<"MemberAdditionBody">;
  return requestJson({ method: "POST", path: membersPath(projectId), body: jsonBody(body), decodeResponse: decodeMember });
}

/** Changes a member's role; the server keeps at least one project administrator. */
export function changeMemberRole(projectId: string, userId: string, role: ProjectRole): Promise<ProjectMember> {
  const body = { role } satisfies ApiSchema<"MemberRoleBody">;
  return requestJson({ method: "PUT", path: `${membersPath(projectId)}/${encodeURIComponent(userId)}`, body: jsonBody(body), decodeResponse: decodeMember });
}

/** Removes a member and their curator assignments. */
export function removeProjectMember(projectId: string, userId: string): Promise<void> {
  return requestWithoutContent({ method: "DELETE", path: `${membersPath(projectId)}/${encodeURIComponent(userId)}` });
}

function membersPath(projectId: string): `/${string}` {
  return `/projects/${encodeURIComponent(projectId)}/members`;
}

function decodeMember(item: unknown): ProjectMember {
  const member = readObject(item, "member");
  const user = readObject(member["user"], "member user");
  return {
    userId: readString(user, "id"),
    displayName: readString(user, "display_name"),
    email: readString(user, "email"),
    role: readOneOf(member, "role", PROJECT_ROLES),
    lastProjectAdministrator: readBoolean(member, "last_project_administrator"),
  };
}
