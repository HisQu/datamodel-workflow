// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readAccessList } from "../../../api/access/accessApi";
import type { AccessList, ListedGroup, SystemGroup } from "../../../api/access/accessModel";
import i18n from "../../../i18n";
import ProjectAccessPage from "./ProjectAccessPage";

const LIST: AccessList = {
  projectId: "fictional-project",
  revision: 1,
  groups: [],
  people: [{ userId: "dora", groupIds: [], itemCurations: [], paths: [] }],
  includableGroupIds: [],
  givable: new Set(),
  itemKinds: [],
  namedGroups: new Map(),
  namedPeople: new Map([["dora", { userId: "dora", displayName: "Dora Fiktiv", email: "dora@example.org", active: true }]]),
};

vi.mock("../../../api/access/accessApi", () => ({
  readAccessList: vi.fn(() => Promise.resolve(LIST)),
  readPersonPanel: vi.fn(() => new Promise(() => undefined)),
}));
vi.mock("../../../api/access/accessRequestsApi", () => ({ listRequestsToDecide: vi.fn(() => Promise.resolve([])) }));
vi.mock("../../../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));
/** The project's rule `new_member_group`, as the test sets it. */
let newMemberGroup: string | null = null;
vi.mock("../projectSettingsContext", () => ({
  useProjectSettings: () => ({
    overview: { project: { projectId: "fictional-project", name: "Fictional register" }, decisions: new Map() },
    settings: { rules: { newMemberGroup }, lastChanges: {} },
    permissionsChanged: () => undefined,
    settingsChanged: () => undefined,
  }),
}));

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
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  newMemberGroup = null;
});

async function open(address: string) {
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: [address] }, createElement(Routes, null, createElement(Route, { path: "/access", element: createElement(ProjectAccessPage) }))));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
}
const pressed = () => [...container.querySelectorAll("button[aria-pressed]")].filter((button) => button.getAttribute("aria-pressed") === "true").map((button) => button.textContent);

// Spec: on a narrow screen a Groups / People switch keeps one column (PV3-7); a person's panel,
// opened by a click or by its address, shows in People with its close control (Sol critique C1).
it("opens on People with the person's panel when the address names a person", async () => {
  await open("/access?person=dora");
  expect(pressed()).toEqual([i18n.t("access.people")]);
  expect(container.querySelector(`button[aria-label="${i18n.t("access.panel.close")}"]`)).not.toBeNull();
});

it("opens on Groups without a person", async () => {
  await open("/access");
  expect(pressed()).toEqual([i18n.t("access.groups")]);
});

const group = (groupId: string, name: string, projectId: string | null, membersManageable: boolean, system: SystemGroup | null = null): ListedGroup => ({
  groupId, name, parentId: null, projectId, system, grants: [], overrides: [], effective: [], fixed: [],
  memberIds: [], peopleIds: [], manageable: true, membersManageable, removableMemberIds: [],
});

// Spec: Johannes, 4 Nov, on adding people to an included installation group (docs/sources/johannes-intent-2026-10-27-frontend.md):
// "Add people" offers every group of the list the server says the viewer may put people into (`membersManageable`),
// the included installation groups among them under their own heading; whatever the viewer may switch on here.
it("offers in Add people the installation groups the viewer may put people into", async () => {
  const groups = [group("register", "Fictional register", null, true), group("leads", "Fictional leads", "fictional-project", false), group("helpers", "Fictional helpers", "fictional-project", true)];
  vi.mocked(readAccessList).mockResolvedValueOnce({ ...LIST, groups, namedGroups: new Map(groups.map((listed) => [listed.groupId, listed])) });
  await open("/access");
  await openAddPeople();

  const select = container.querySelector("select");
  const options = [...(select?.querySelectorAll("option") ?? [])].map((option) => ({ name: option.textContent, heading: option.closest("optgroup")?.label ?? null }));
  expect(options).toEqual([
    { name: "Fictional helpers", heading: null },
    { name: "Fictional register", heading: i18n.t("access.installationGroups") },
  ]);
});

async function openAddPeople() {
  const add = [...container.querySelectorAll("button")].find((button) => button.textContent === i18n.t("access.addPeople"));
  await act(async () => { add?.click(); await Promise.resolve(); });
}

// Spec: Johannes, 17 Nov 09:07: "join links being reader by default makese sense b4 any
// adjustments"; accounts.md GS-5: one rule, the group new members join, presets Add people as it
// presets a new join link.
it("starts Add people at the project's Readers until the project chooses another group for new members", async () => {
  const groups = [group("helpers", "Fictional helpers", "fictional-project", true), group("readers", "Readers", "fictional-project", true, "readers")];
  const served = { ...LIST, groups, namedGroups: new Map(groups.map((listed) => [listed.groupId, listed])) };
  const chosen = () => container.querySelector("select")?.selectedOptions[0]?.textContent;

  vi.mocked(readAccessList).mockResolvedValueOnce(served);
  await open("/access");
  await openAddPeople();
  expect(chosen()).toBe(i18n.t("access.systemGroups.readers"));

  await act(async () => { root.unmount(); await Promise.resolve(); });
  root = createRoot(container);
  newMemberGroup = "helpers";
  vi.mocked(readAccessList).mockResolvedValueOnce(served);
  await open("/access");
  await openAddPeople();
  expect(chosen()).toBe("Fictional helpers");
});
