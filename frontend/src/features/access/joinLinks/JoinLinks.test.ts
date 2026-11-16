// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessList, ListedGroup, Permission, SystemGroup } from "../../../api/access/accessModel";
import { listInvitationGroups } from "../../../api/groupsApi";
import { listJoinLinks, makeJoinLink, type JoinLink } from "../../../api/joinLinksApi";
import i18n from "../../../i18n";
import { groupNamer } from "../model/groupNames";
import JoinLinks from "./JoinLinks";

vi.mock("../../../api/joinLinksApi", () => ({
  listJoinLinks: vi.fn(), makeJoinLink: vi.fn(), revokeJoinLink: vi.fn(),
  joinLinkAddress: (secret: string, origin: string) => `${origin}/join#secret=${secret}`,
}));
vi.mock("../../../api/groupsApi", () => ({ listInvitationGroups: vi.fn() }));

const PROJECT = "fictional-project";
/** One of the project's groups as its list serves it; the list runs from the most powerful down. */
function group(groupId: string, name: string, system: SystemGroup | null, permissions: readonly Permission[]): ListedGroup {
  const grants = permissions.map((permission) => ({ permission, itemKind: null }));
  return {
    groupId, name, parentId: null, projectId: PROJECT, system, grants, overrides: [], effective: grants, fixed: [],
    memberIds: [], peopleIds: [], manageable: true, membersManageable: true, removableMemberIds: [],
  };
}
const ADMINISTRATORS = group("fictional-administrators", "Administrators", "project_administrators", ["view", "propose", "release", "manage_people", "change_rules", "delete_project"]);
const CONTRIBUTORS = group("fictional-contributors", "Contributors", "contributors", ["view", "propose"]);
const SEMINAR = group("fictional-seminar", "Seminar", null, ["view"]);
const READERS = group("fictional-readers", "Readers", "readers", ["view"]);

function listOf(groups: readonly ListedGroup[]): AccessList {
  return {
    projectId: PROJECT, revision: 1, groups, people: [], includableGroupIds: [], givable: new Set(), itemKinds: [],
    namedGroups: new Map(groups.map((listed) => [listed.groupId, listed])), namedPeople: new Map(),
  };
}

function linkInto(listed: ListedGroup): JoinLink {
  return {
    linkId: `link-${listed.groupId}`, groupId: listed.groupId, groupName: listed.name, madeBy: "Bruno Beispiel",
    madeAt: "2026-11-16T19:45:00Z", expiresAt: "2026-11-23T19:45:00Z", maximumUses: 25, uses: 0, state: "active",
  };
}

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  vi.clearAllMocks();
});

async function show(list: AccessList, language: string) {
  await i18n.changeLanguage(language);
  await act(async () => {
    root.render(createElement(JoinLinks, { projectId: PROJECT, list, namer: groupNamer(i18n.t, list) }));
    await Promise.resolve();
    await Promise.resolve();
  });
}
const press = (name: string) => act(async () => {
  [...document.querySelectorAll("button")].find((candidate) => candidate.textContent === name)?.click();
  await Promise.resolve();
  await Promise.resolve();
});
const chosenGroup = () => {
  const select = document.querySelector<HTMLSelectElement>("select");
  return select?.selectedOptions[0]?.textContent;
};

// Spec: IM-PROJECTS Permissions (F133): "a default group for new users, invitations that carry a
// preset role". Walk dmw-sandbox-join-links-bad88625-7b7d: the dialog preset Administrators, who
// may manage and delete.
it("presets a new link to the project's default group for new members and says what joining gives", async () => {
  const list = listOf([ADMINISTRATORS, CONTRIBUTORS, SEMINAR, READERS]);
  vi.mocked(listJoinLinks).mockResolvedValue([]);
  vi.mocked(listInvitationGroups).mockResolvedValue(list.groups.map(({ groupId, name, projectId, parentId }) => ({ groupId, name, projectId, parentId })));
  await show(list, "en");
  await press(i18n.t("access.joinLinks.new"));

  expect(chosenGroup()).toBe("Contributors");
  const gives = [...document.querySelectorAll("p")].find((line) => line.textContent.startsWith(i18n.t("access.joinLinks.gives")))?.textContent ?? "";
  expect(gives).toContain(i18n.t("access.short.propose"));
  expect(gives).not.toContain(i18n.t("access.short.manage_people"));
});

it("presets the least powerful group the maker may give where Contributors is not among them", async () => {
  const list = listOf([ADMINISTRATORS, SEMINAR, READERS]);
  vi.mocked(listJoinLinks).mockResolvedValue([]);
  vi.mocked(listInvitationGroups).mockResolvedValue(list.groups.map(({ groupId, name, projectId, parentId }) => ({ groupId, name, projectId, parentId })));
  await show(list, "en");
  await press(i18n.t("access.joinLinks.new"));

  expect(chosenGroup()).toBe("Readers");
});

// Spec: one owner for a group's shown name (groupNamer). The walk's German page said
// "Administrators" in its join links and "Administrierende" in its group list.
it("names DMW's own groups in its links, its dialog and the issued link as the group list does", async () => {
  const list = listOf([ADMINISTRATORS, CONTRIBUTORS, READERS]);
  vi.mocked(listJoinLinks).mockResolvedValue([linkInto(ADMINISTRATORS)]);
  vi.mocked(listInvitationGroups).mockResolvedValue(list.groups.map(({ groupId, name, projectId, parentId }) => ({ groupId, name, projectId, parentId })));
  vi.mocked(makeJoinLink).mockResolvedValue({ link: linkInto(READERS), secret: "dmwj_fictional-seminar" });
  await show(list, "de");

  expect(container.textContent).toContain("Administrierende");
  expect(container.textContent).not.toContain("Administrators");

  await press(i18n.t("access.joinLinks.new"));
  expect([...document.querySelectorAll("option")].map((option) => option.textContent)).toContain("Mitwirkende");
  await act(async () => {
    document.querySelector<HTMLSelectElement>("select")?.form?.requestSubmit();
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });
  expect(document.body.textContent).toContain("Lesende");
  expect(document.body.textContent).not.toContain("Readers");
});
