// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import i18n from "../../../i18n";
import type { AccessChanges } from "../changes/useAccessChanges";
import { groupNamer } from "../model/groupNames";
import GroupMembers from "./GroupMembers";

vi.mock("../../../api/access/accessApi", () => ({ suggestGroupMembers: vi.fn() }));
vi.mock("../../../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));

const CONTRIBUTORS: ListedGroup = {
  groupId: "fictional-contributors",
  name: "Contributors",
  parentId: null,
  projectId: "fictional-project",
  system: "contributors",
  grants: [],
  overrides: [],
  effective: [],
  fixed: [],
  memberIds: ["dora", "bruno"],
  peopleIds: ["dora", "bruno"],
  manageable: true,
  membersManageable: true,
  removableMemberIds: ["dora"],
};
const person = (userId: string, displayName: string) =>
  [userId, { userId, displayName, email: `${userId}@example.org`, active: true }] as const;
const LIST: AccessList = {
  projectId: "fictional-project",
  revision: 1,
  groups: [CONTRIBUTORS],
  // Bruno's highest group is Administrators, above the viewer's: the viewer may not take him out.
  people: [
    { userId: "dora", groupIds: ["fictional-contributors"], itemCurations: [], paths: [] },
    { userId: "bruno", groupIds: ["fictional-administrators", "fictional-contributors"], itemCurations: [], paths: [] },
  ],
  includableGroupIds: [],
  givable: new Set(["view"]),
  itemKinds: [],
  namedGroups: new Map([[CONTRIBUTORS.groupId, CONTRIBUTORS]]),
  namedPeople: new Map([person("dora", "Dora Fiktiv"), person("bruno", "Bruno Beispiel")]),
};
const CHANGES: AccessChanges = { run: vi.fn(), busy: false, feedback: null, clear: vi.fn() };

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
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
});

// Spec: taking someone out of a group needs their highest group below the viewer's own
// (accounts.md GS-3); the server says so per group, for its own members (Sol round 4, R5).
it("offers to take out only the people the viewer may manage", async () => {
  await act(async () => {
    root.render(
      createElement(GroupMembers, {
        group: CONTRIBUTORS,
        list: LIST,
        namer: groupNamer(i18n.t, LIST),
        changes: CHANGES,
      }),
    );
    await Promise.resolve();
  });
  const takeOut = [...container.querySelectorAll("button[aria-label]")].map((button) =>
    button.getAttribute("aria-label"),
  );
  expect(takeOut).toEqual([i18n.t("access.takeOut", { name: "Dora Fiktiv", group: "Contributors" })]);
});

const show = (group: ListedGroup) =>
  act(async () => {
    root.render(createElement(GroupMembers, { group, list: LIST, namer: groupNamer(i18n.t, LIST), changes: CHANGES }));
    await Promise.resolve();
  });
const REGISTER: ListedGroup = {
  ...CONTRIBUTORS,
  groupId: "fictional-register",
  name: "Fictional register",
  projectId: null,
  system: null,
};

// Spec: an included installation group's members change by the installation's rule, which the
// server answers for this list (`membersManageable`; Johannes, 4 Nov, on adding people to an included
// installation group, docs/sources/johannes-intent-2026-10-27-frontend.md): who may, changes them here
// too; anyone else is told where they are changed.
it("changes an included installation group's members where the server says the viewer may", async () => {
  await show(REGISTER);
  expect([...container.querySelectorAll("button")].map((button) => button.textContent)).toContain(i18n.t("access.add"));
  expect(container.textContent).not.toContain(i18n.t("access.membersInAdministration"));

  await show({ ...REGISTER, membersManageable: false, removableMemberIds: [] });
  expect(container.querySelectorAll("button")).toHaveLength(0);
  expect(container.textContent).toContain(i18n.t("access.membersInAdministration"));
});
