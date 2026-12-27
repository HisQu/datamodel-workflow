// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessList, ListedGroup, SystemGroup } from "../../../api/access/accessModel";
import { listInvitationGroups } from "../../../api/groupsApi";
import { invite } from "../../../api/invitationsApi";
import { listJoinLinks, type JoinLink } from "../../../api/joinLinksApi";
import type * as InvitationsApi from "../../../api/invitationsApi";
import i18n from "../../../i18n";
import type { AccessChanges } from "../changes/useAccessChanges";
import { groupNamer } from "../model/groupNames";
import GroupScreen from "./GroupScreen";

vi.mock("../../../api/access/accessApi", () => ({ suggestGroupMembers: vi.fn() }));
vi.mock("../../../api/groupsApi", () => ({ listInvitationGroups: vi.fn() }));
vi.mock("../../../api/joinLinksApi", () => ({
  listJoinLinks: vi.fn(),
  makeJoinLink: vi.fn(),
  revokeJoinLink: vi.fn(),
  joinLinkAddress: (secret: string) => secret,
}));
vi.mock("../../../api/invitationsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof InvitationsApi>()),
  invite: vi.fn(),
}));

const group = (groupId: string, system: SystemGroup | null): ListedGroup => ({
  groupId,
  name: groupId,
  parentId: null,
  projectId: "fictional-project",
  system,
  grants: [],
  overrides: [],
  effective: [],
  fixed: [],
  memberIds: [],
  peopleIds: [],
  manageable: true,
  membersManageable: true,
  removableMemberIds: [],
});
const GROUPS = [
  group("administrators", "project_administrators"),
  group("curators", "curators"),
  group("contributors", "contributors"),
];
const LIST: AccessList = {
  projectId: "fictional-project",
  revision: 1,
  groups: GROUPS,
  people: [],
  includableGroupIds: [],
  givable: new Set(),
  itemKinds: [],
  namedGroups: new Map(GROUPS.map((listed) => [listed.groupId, listed])),
  namedPeople: new Map(),
};
const link = (groupId: string): JoinLink => ({
  linkId: `link-${groupId}`,
  groupId,
  groupName: groupId,
  madeBy: "Bruno Beispiel",
  madeAt: "2026-11-17T09:00:00Z",
  expiresAt: "2026-11-24T09:00:00Z",
  maximumUses: 5,
  uses: 0,
  state: "active",
});
/** The list a people manager reads: what they may give. */
const MANAGING: AccessList = { ...LIST, givable: new Set(["view", "manage_people"]) };

const CHANGES: AccessChanges = { run: vi.fn(), busy: false, feedback: null, clear: vi.fn() };

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(listJoinLinks).mockResolvedValue([]);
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

const showGroup = (list: AccessList, groupId: string) =>
  act(async () => {
    const screen = createElement(GroupScreen, {
      list,
      groupId,
      projectName: "Fictional register",
      namer: groupNamer(i18n.t, list),
      changes: CHANGES,
      back: { path: "/access", label: "Access" },
      removal: null,
    });
    root.render(createElement(MemoryRouter, null, screen));
    await Promise.resolve();
  });
const buttonNamed = (name: string) =>
  [...document.querySelectorAll("button")].find((button) => button.textContent === name);
const settle = () =>
  new Promise((resolve) => {
    setTimeout(resolve, 0);
  });

// Spec: a group's screen offers the same menu as its row in the list, with only what the viewer
// may do: a starter group can't be renamed or removed, but moves (Sol critique C13).
it("offers on a group's screen the moves its row offers, and no rename for DMW's own group", async () => {
  await act(async () => {
    const screen = createElement(GroupScreen, {
      list: LIST,
      groupId: "contributors",
      projectName: "Fictional register",
      namer: groupNamer(i18n.t, LIST),
      changes: CHANGES,
      back: { path: "/access", label: "Access" },
      removal: null,
    });
    root.render(createElement(MemoryRouter, null, screen));
    await Promise.resolve();
  });
  const name = i18n.t("access.systemGroups.contributors");
  const trigger = container.querySelector<HTMLButtonElement>(
    `button[aria-label="${i18n.t("access.groupMenu", { group: name })}"]`,
  );
  await act(async () => {
    trigger?.click();
    await Promise.resolve();
  });

  const items = [...container.querySelectorAll("[role=menuitem]")].map((item) => item.textContent);
  expect(items).toEqual([i18n.t("access.systemGroups.curators")]);
  expect(container.textContent).toContain(i18n.t("access.moveAbove"));
});

// Spec: R3-4 / GS-7: whoever may manage a group invites into it from its screen; never into
// Everyone, which is every account.
it("offers Invite on a group the viewer manages, and not on one they don't, nor on Everyone", async () => {
  const unmanaged: ListedGroup = { ...group("historians", null), manageable: false };
  const groups = [...GROUPS, unmanaged, group("everyone", "everyone")];
  const list: AccessList = { ...LIST, groups, namedGroups: new Map(groups.map((listed) => [listed.groupId, listed])) };

  await showGroup(list, "contributors");
  expect(buttonNamed(i18n.t("access.invite.button"))).toBeDefined();
  await showGroup(list, "historians");
  expect(buttonNamed(i18n.t("access.invite.button"))).toBeUndefined();
  await showGroup(list, "everyone");
  expect(buttonNamed(i18n.t("access.invite.button"))).toBeUndefined();
});

// Spec: R3-4: addresses, then Send; each address gets its own invitation carrying the group, with
// no role and no approval, and its link shows once; an address the server refuses stays, with why.
it("sends one invitation per address carrying the group, shows each link, and keeps a refused address", async () => {
  vi.mocked(invite).mockImplementation((request) =>
    request.email === "ida@example.org"
      ? Promise.reject(new TypeError("Fictional network failure"))
      : Promise.resolve({
          invitationId: "fictional-invitation",
          email: request.email,
          expiresAt: "2026-11-08T09:00:00Z",
          acceptanceToken: "fictional-token",
        }),
  );
  await showGroup(LIST, "contributors");
  await act(async () => {
    buttonNamed(i18n.t("access.invite.button"))?.click();
    await Promise.resolve();
  });

  const field = document.querySelector<HTMLInputElement>('input[inputmode="email"]');
  await act(async () => {
    if (field === null) return;
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(
      field,
      "gus@example.org, ida@example.org",
    );
    field.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    buttonNamed(i18n.t("access.invite.send", { count: 2 }))?.click();
    await settle();
  });

  expect(vi.mocked(invite).mock.calls.map(([request]) => request)).toEqual([
    { email: "gus@example.org", accountRole: "member", groups: ["contributors"] },
    { email: "ida@example.org", accountRole: "member", groups: ["contributors"] },
  ]);
  const links = [
    ...document.querySelectorAll<HTMLInputElement>(`input[aria-label="${i18n.t("projects.invitation.link")}"]`),
  ];
  expect(links.map((link) => link.value)).toEqual([expect.stringContaining("fictional-token")]);
  expect(buttonNamed(i18n.t("access.invite.send", { count: 1 }))).toBeDefined();
  expect(
    document.querySelector(
      `button[aria-label="${i18n.t("access.invite.removeAddress", { address: "ida@example.org" })}"]`,
    ),
  ).not.toBeNull();
});

// Spec: Johannes, 17 Nov 09:07: "you create them from within a group most of the times": a join
// link made from a project group's screen starts at that group, not at the project's new-member group.
it("starts a join link made from a group's screen at that group", async () => {
  vi.mocked(listInvitationGroups).mockResolvedValue(
    GROUPS.map(({ groupId, name, projectId, parentId }) => ({ groupId, name, projectId, parentId })),
  );
  await showGroup(MANAGING, "curators");
  await act(async () => {
    buttonNamed(i18n.t("access.joinLinks.new"))?.click();
    await settle();
  });

  expect(document.querySelector<HTMLSelectElement>("select")?.selectedOptions[0]?.textContent).toBe(
    i18n.t("access.systemGroups.curators"),
  );
});

// Spec: walk 4 of 17 Nov, fault 7: a link made from a group's page showed only in the Access
// page's list. The group's page lists its own links, with Revoke as the Access page has it.
it("lists on a group's page the join links into that group only, with Revoke", async () => {
  vi.mocked(listJoinLinks).mockResolvedValue([link("curators"), link("contributors")]);
  await showGroup(MANAGING, "curators");
  await act(async () => {
    await settle();
  });

  const rows = [...container.querySelectorAll("li")].filter((row) =>
    row.textContent.includes(i18n.t("access.joinLinks.revoke")),
  );
  expect(rows.map((row) => row.querySelector("p")?.textContent)).toEqual([i18n.t("access.systemGroups.curators")]);
});

// Spec: Sol's round of 17 Nov, P2: the server lets whoever manages the project's people list and
// revoke every join link (`manage_members`), and the Access page shows them; a group ranked above
// the manager's own hid its links. Its page lists them with Revoke; only New join link, like
// inviting, needs a group one may invite into.
it("lists and revokes a higher group's links for a people manager, without New join link", async () => {
  vi.mocked(listJoinLinks).mockResolvedValue([link("curators")]);
  const above: AccessList = {
    ...MANAGING,
    groups: MANAGING.groups.map((listed) =>
      listed.groupId === "curators" ? { ...listed, manageable: false } : listed,
    ),
  };
  await showGroup(above, "curators");
  await act(async () => {
    await settle();
  });

  expect(buttonNamed(i18n.t("access.joinLinks.revoke"))).toBeDefined();
  expect(buttonNamed(i18n.t("access.joinLinks.new"))).toBeUndefined();
  expect(buttonNamed(i18n.t("access.invite.button"))).toBeUndefined();
});
