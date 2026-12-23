// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessList, ListedGroup, Permission, SystemGroup } from "../../../api/access/accessModel";
import { listInvitationGroups } from "../../../api/groupsApi";
import { listJoinLinks, type JoinLink, type JoinLinkState, makeJoinLink } from "../../../api/joinLinksApi";
import i18n from "../../../i18n";
import { groupNamer } from "../model/groupNames";
import JoinLinks from "./JoinLinks";
import { formatDateTime } from "../../../shared/formatting/dateTimes";

vi.mock("../../../api/joinLinksApi", () => ({
  listJoinLinks: vi.fn(),
  makeJoinLink: vi.fn(),
  revokeJoinLink: vi.fn(),
  joinLinkAddress: (secret: string, origin: string) => `${origin}/join#secret=${secret}`,
}));
vi.mock("../../../api/groupsApi", () => ({ listInvitationGroups: vi.fn() }));

const PROJECT = "fictional-project";
/** One of the project's groups as its list serves it; the list runs from the most powerful down. */
function group(
  groupId: string,
  name: string,
  system: SystemGroup | null,
  permissions: readonly Permission[],
): ListedGroup {
  const grants = permissions.map((permission) => ({ permission, itemKind: null }));
  return {
    groupId,
    name,
    parentId: null,
    projectId: PROJECT,
    system,
    grants,
    overrides: [],
    effective: grants,
    fixed: [],
    memberIds: [],
    peopleIds: [],
    manageable: true,
    membersManageable: true,
    removableMemberIds: [],
  };
}
const ADMINISTRATORS = group("fictional-administrators", "Administrators", "project_administrators", [
  "view",
  "propose",
  "release",
  "manage_people",
  "change_rules",
  "delete_project",
]);
const CONTRIBUTORS = group("fictional-contributors", "Contributors", "contributors", ["view", "propose"]);
const SEMINAR = group("fictional-seminar", "Seminar", null, ["view"]);
const READERS = group("fictional-readers", "Readers", "readers", ["view"]);

function listOf(groups: readonly ListedGroup[]): AccessList {
  return {
    projectId: PROJECT,
    revision: 1,
    groups,
    people: [],
    includableGroupIds: [],
    givable: new Set(),
    itemKinds: [],
    namedGroups: new Map(groups.map((listed) => [listed.groupId, listed])),
    namedPeople: new Map(),
  };
}

function linkInto(listed: ListedGroup): JoinLink {
  return {
    linkId: `link-${listed.groupId}`,
    groupId: listed.groupId,
    groupName: listed.name,
    madeBy: "Bruno Beispiel",
    madeAt: "2026-11-16T19:45:00Z",
    expiresAt: "2026-11-23T19:45:00Z",
    maximumUses: 25,
    uses: 0,
    state: "active",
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
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.clearAllMocks();
});

async function show(list: AccessList, language: string, preset?: string) {
  await i18n.changeLanguage(language);
  await act(async () => {
    root.render(createElement(JoinLinks, { projectId: PROJECT, list, namer: groupNamer(i18n.t, list), preset }));
    await Promise.resolve();
    await Promise.resolve();
  });
}
const press = (name: string) =>
  act(async () => {
    [...document.querySelectorAll("button")].find((candidate) => candidate.textContent === name)?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
const chosenGroup = () => {
  const select = document.querySelector<HTMLSelectElement>("select");
  return select?.selectedOptions[0]?.textContent;
};

// Spec: IM-PROJECTS Permissions (F133): "a default group for new users, invitations that carry a
// preset role"; Johannes, 17 Nov 09:07: "those should be comfigurable by the project". Walk
// dmw-sandbox-join-links-bad88625-7b7d: the dialog preset Administrators, who may manage and delete.
it("presets a new link to the group the project's new members join and says what joining gives", async () => {
  const list = listOf([ADMINISTRATORS, CONTRIBUTORS, SEMINAR, READERS]);
  vi.mocked(listJoinLinks).mockResolvedValue([]);
  vi.mocked(listInvitationGroups).mockResolvedValue(
    list.groups.map(({ groupId, name, projectId, parentId }) => ({ groupId, name, projectId, parentId })),
  );
  await show(list, "en", CONTRIBUTORS.groupId);
  await press(i18n.t("access.joinLinks.new"));

  expect(chosenGroup()).toBe("Contributors");
  // Round 4 of 16 Nov, item 1: by the permissions' full names, one a line, not the chips' short ones.
  expect([...document.querySelectorAll("p")].map((line) => line.textContent)).toContain(
    i18n.t("access.joinLinks.gives"),
  );
  expect([...document.querySelectorAll("li")].map((line) => line.textContent)).toEqual([
    i18n.t("access.permissions.view"),
    i18n.t("access.permissions.propose"),
  ]);
});

it("presets the least powerful group the maker may give where the preset group is not among them", async () => {
  const list = listOf([ADMINISTRATORS, CONTRIBUTORS, SEMINAR, READERS]);
  vi.mocked(listJoinLinks).mockResolvedValue([]);
  vi.mocked(listInvitationGroups).mockResolvedValue(
    [ADMINISTRATORS, SEMINAR].map(({ groupId, name, projectId, parentId }) => ({ groupId, name, projectId, parentId })),
  );
  await show(list, "en", READERS.groupId);
  await press(i18n.t("access.joinLinks.new"));

  expect(chosenGroup()).toBe("Seminar");
  // Walk 5 of 17 Nov, fault 3: one line says why it starts elsewhere.
  expect(document.body.textContent).toContain(
    i18n.t("access.newMembers.startsElsewhere", { group: i18n.t("access.systemGroups.readers"), start: "Seminar" }),
  );
});

// Spec: one owner for a group's shown name (groupNamer). The walk's German page said
// "Administrators" in its join links and "Administrierende" in its group list.
it("names DMW's own groups in its links, its dialog and the issued link as the group list does", async () => {
  const list = listOf([ADMINISTRATORS, CONTRIBUTORS, READERS]);
  vi.mocked(listJoinLinks).mockResolvedValue([linkInto(ADMINISTRATORS)]);
  vi.mocked(listInvitationGroups).mockResolvedValue(
    list.groups.map(({ groupId, name, projectId, parentId }) => ({ groupId, name, projectId, parentId })),
  );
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

// Spec: round 4 of 16 Nov, item 2: "This link puts up to 5 people into Contributors until <date>"
// read like a membership that ends. The issued link says three things apart: the group joined,
// how many people, and when the link expires; its list row says how many joined and the same expiry.
it("says apart which group a new link joins, how many people it admits and when the link expires", async () => {
  const list = listOf([CONTRIBUTORS, READERS]);
  vi.mocked(listJoinLinks).mockResolvedValue([]);
  vi.mocked(listInvitationGroups).mockResolvedValue(
    list.groups.map(({ groupId, name, projectId, parentId }) => ({ groupId, name, projectId, parentId })),
  );
  vi.mocked(makeJoinLink).mockResolvedValue({ link: linkInto(CONTRIBUTORS), secret: "dmwj_fictional-contributors" });
  await show(list, "en");
  await press(i18n.t("access.joinLinks.new"));
  await act(async () => {
    document.querySelector<HTMLSelectElement>("select")?.form?.requestSubmit();
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });

  const said = [...document.querySelectorAll("[role=status] dt")].map((term) => [
    term.textContent,
    term.nextElementSibling?.textContent,
  ]);
  expect(said).toEqual([
    [i18n.t("access.joinLinks.group"), "Contributors"],
    [i18n.t("access.joinLinks.admits"), i18n.t("access.joinLinks.people", { count: 25 })],
    [i18n.t("access.joinLinks.expires"), formatDateTime("2026-11-23T19:45:00Z", "en")],
  ]);
});

// A use can stay spent when a join's membership write failed (JoinLinkService.join), so the row
// counts places used, not people who joined (Sol review of e8eddaa72).
it("says in a link's row how many of its places are used, and when the link expires", async () => {
  const list = listOf([CONTRIBUTORS, READERS]);
  vi.mocked(listJoinLinks).mockResolvedValue([linkIn("active", 2)]);
  await show(list, "en");

  const row = container.querySelector("li")?.textContent ?? "";
  expect(row).toContain(i18n.t("access.joinLinks.placesUsed", { uses: 2, count: 5 }));
  expect(row).toContain(i18n.t("access.joinLinks.expiresAt", { at: formatDateTime("2026-11-23T19:45:00Z", "en") }));
});

function linkIn(state: JoinLinkState, uses: number): JoinLink {
  return { ...linkInto(CONTRIBUTORS), linkId: `link-${state}`, state, uses, maximumUses: 5 };
}

// Spec: round 4 of 16 Nov, item 4, decided from the data model: a join takes its use first and gives
// it back when the membership was not written (JoinLinkRepository.give_back), so a used-up link
// can admit again; revoking it stops that, and its confirmation says so. An expired link never
// admits again, so revoking it changes nothing and is not offered.
it("offers Revoke on a used-up link, saying what it still stops, and not on an expired one", async () => {
  const list = listOf([CONTRIBUTORS, READERS]);
  vi.mocked(listJoinLinks).mockResolvedValue([linkIn("used_up", 5), linkIn("expired", 1), linkIn("revoked", 0)]);
  await show(list, "en");

  const revokable = [...container.querySelectorAll("li")].filter((row) => row.querySelector("button") !== null);
  expect(revokable).toHaveLength(1);
  expect(revokable[0]?.textContent).toContain(i18n.t("access.joinLinks.states.used_up"));
  await press(i18n.t("access.joinLinks.revoke"));
  expect(document.body.textContent).toContain(i18n.t("access.joinLinks.revokeUsedUp"));
});
