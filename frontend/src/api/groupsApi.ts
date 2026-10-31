import type { ApiSchema } from "./apiSchema";
import { readStringList } from "./content/contentDecoders";
import { jsonBody, requestJson, requestWithoutContent, withQuery } from "./http/httpClient";
import { readArray, readNullableString, readObject, readOneOf, readString, type JsonObject } from "./http/jsonDecoding";
import { PROJECT_ROLE_CHOICES, type ProjectRole } from "./projectsApi";

/**
 * Permission groups (F18, built provisionally, awaiting acceptance): administrators set up
 * installation groups, which may sit inside one another; a project has groups of its own and
 * gives groups roles. A person holds the strongest role their membership or a group gives.
 * Routes: `server/src/dmw/api/routes/accounts/groups.py`.
 */

export interface GroupPerson {
  readonly userId: string;
  readonly displayName: string;
}

export interface Group {
  readonly groupId: string;
  readonly name: string;
  /** The project a project group belongs to; `null` for an installation group. */
  readonly projectId: string | null;
  /** The installation group it sits in. */
  readonly parentId: string | null;
}

export interface GroupWithMembers extends Group {
  readonly members: readonly GroupPerson[];
}

export interface ProjectGroup extends GroupWithMembers {
  /** `null`: a group that holds no role here, its own or one that only curates. */
  readonly role: ProjectRole | null;
  /** The item kinds the group curates here (F133). */
  readonly curatedKinds: readonly string[];
  /** Everyone the role and curation reach: the members and those of the groups inside it. */
  readonly peopleReached: readonly GroupPerson[];
}

const GROUPS_PATH = "/accounts/groups";

export function listInstallationGroups(signal?: AbortSignal): Promise<readonly GroupWithMembers[]> {
  return requestJson({ method: "GET", path: GROUPS_PATH, signal, decodeResponse: (body) => readArray(body, "groups", (item) => decodeWithMembers(readObject(item, "group"))) });
}

export function createInstallationGroup(name: string, parentId: string | null): Promise<Group> {
  const body = { name, parent_id: parentId } satisfies ApiSchema<"GroupCreationBody">;
  return requestJson({ method: "POST", path: GROUPS_PATH, body: jsonBody(body), decodeResponse: (response) => decodeGroup(readObject(response, "group")) });
}

/** Renames a group; for an installation group, also moves it (`null`: to the top). */
export function changeGroup(groupId: string, name: string, parentId: string | null): Promise<Group> {
  const body = { name, parent_id: parentId } satisfies ApiSchema<"GroupChangeBody">;
  return requestJson({ method: "PUT", path: groupPath(groupId), body: jsonBody(body), decodeResponse: (response) => decodeGroup(readObject(response, "group")) });
}

/** Removes a group, its members and the roles projects give it. */
export function deleteGroup(groupId: string): Promise<void> {
  return requestWithoutContent({ method: "DELETE", path: groupPath(groupId) });
}

export function addGroupMember(groupId: string, userId: string): Promise<void> {
  const body = { user_id: userId } satisfies ApiSchema<"GroupMemberBody">;
  return requestWithoutContent({ method: "POST", path: `${groupPath(groupId)}/members`, body: jsonBody(body) });
}

export function removeGroupMember(groupId: string, userId: string): Promise<void> {
  return requestWithoutContent({ method: "DELETE", path: `${groupPath(groupId)}/members/${encodeURIComponent(userId)}` });
}

/** The groups the project gives a role, and its own groups. */
export function listProjectGroups(projectId: string, signal?: AbortSignal): Promise<readonly ProjectGroup[]> {
  return requestJson({
    method: "GET",
    path: projectGroupsPath(projectId),
    signal,
    decodeResponse: (body) => readArray(body, "project groups", (item) => {
      const group = readObject(item, "project group");
      const role = readNullableString(group, "role");
      return {
        ...decodeWithMembers(group),
        role: role === null ? null : readOneOf(group, "role", PROJECT_ROLE_CHOICES),
        curatedKinds: readStringList(group, "curated_kinds"),
        peopleReached: readArray(group["people_reached"], "people reached", (person) => decodePerson(readObject(person, "person"))),
      };
    }),
  });
}

export function createProjectGroup(projectId: string, name: string): Promise<Group> {
  const body = { name, parent_id: null } satisfies ApiSchema<"GroupCreationBody">;
  return requestJson({ method: "POST", path: projectGroupsPath(projectId), body: jsonBody(body), decodeResponse: (response) => decodeGroup(readObject(response, "group")) });
}

/** The groups the project could give a role (those who manage members). */
export function listGrantableGroups(projectId: string, signal?: AbortSignal): Promise<readonly Group[]> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/grantable-groups`,
    signal,
    decodeResponse: (body) => readArray(body, "groups", (item) => decodeGroup(readObject(item, "group"))),
  });
}

/** Gives the group a role in the project, or changes the one it has. */
export function giveGroupRole(projectId: string, groupId: string, role: ProjectRole): Promise<void> {
  const body = { role } satisfies ApiSchema<"GroupRoleBody">;
  return requestWithoutContent({ method: "PUT", path: rolePath(projectId, groupId), body: jsonBody(body) });
}

export function takeGroupRole(projectId: string, groupId: string): Promise<void> {
  return requestWithoutContent({ method: "DELETE", path: rolePath(projectId, groupId) });
}

/** The groups the user may name in an invitation, into a project or none, as the server's
 * rule says (F133): installation groups for administrators, a project's own groups. */
export function listInvitationGroups(projectId: string | null, signal?: AbortSignal): Promise<readonly Group[]> {
  return requestJson({
    method: "GET",
    path: withQuery("/accounts/invitations/groups", { project_id: projectId }),
    signal,
    decodeResponse: (body) => readArray(body, "invitation groups", (item) => decodeGroup(readObject(item, "group"))),
  });
}

/** Sets every item kind the group curates in the project; none takes its curation (F133). */
export function setGroupCuration(projectId: string, groupId: string, kinds: readonly string[]): Promise<void> {
  const body = { kinds: [...kinds] } satisfies ApiSchema<"GroupCurationBody">;
  return requestWithoutContent({
    method: "PUT",
    path: `${projectGroupsPath(projectId)}/${encodeURIComponent(groupId)}/curation`,
    body: jsonBody(body),
  });
}

function groupPath(groupId: string): `/${string}` {
  return `${GROUPS_PATH}/${encodeURIComponent(groupId)}`;
}

function projectGroupsPath(projectId: string): `/${string}` {
  return `/projects/${encodeURIComponent(projectId)}/groups`;
}

function rolePath(projectId: string, groupId: string): `/${string}` {
  return `${projectGroupsPath(projectId)}/${encodeURIComponent(groupId)}/role`;
}

function decodeGroup(group: JsonObject): Group {
  return {
    groupId: readString(group, "group_id"),
    name: readString(group, "name"),
    projectId: readNullableString(group, "project_id"),
    parentId: readNullableString(group, "parent_id"),
  };
}

function decodeWithMembers(group: JsonObject): GroupWithMembers {
  return { ...decodeGroup(group), members: readArray(group["members"], "members", (person) => decodePerson(readObject(person, "person"))) };
}

function decodePerson(person: JsonObject): GroupPerson {
  return { userId: readString(person, "user_id"), displayName: readString(person, "display_name") };
}
