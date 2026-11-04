// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readPersonPanel } from "../../../api/access/accessApi";
import type { AccessList, ListedGroup, PersonPanel as Panel } from "../../../api/access/accessModel";
import i18n from "../../../i18n";
import type { AccessChanges } from "../changes/useAccessChanges";
import PersonPanel from "./PersonPanel";

vi.mock("../../../api/access/accessApi", () => ({ readPersonPanel: vi.fn() }));
vi.mock("../../../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));

const LIST: AccessList = {
  projectId: "fictional-project", revision: 1, groups: [], people: [], includableGroupIds: [], givable: new Set(), itemKinds: [],
  namedGroups: new Map(), namedPeople: new Map(),
};
const CLARA = { userId: "fictional-clara", displayName: "Clara Muster", email: "clara.muster@example.org", active: true };
const panel = (managers: Panel["managers"]): Panel => ({ person: CLARA, lines: [], managers, namedGroups: new Map() });
const CHANGES: AccessChanges = { run: vi.fn(), busy: false, feedback: null };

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
  vi.clearAllMocks();
});

const show = (managers: Panel["managers"], list: AccessList = LIST) =>
  act(async () => {
    vi.mocked(readPersonPanel).mockResolvedValue(panel(managers));
    root.render(createElement(PersonPanel, { key: managers.length, projectId: "fictional-project", userId: CLARA.userId, list, changes: CHANGES, onClose: vi.fn() }));
    await Promise.resolve();
    await Promise.resolve();
  });

// Spec: Sol critique C12 (21923ae51, PersonPanelBody.managers): the panel names the people who may
// change this person's access, not their groups; Administrators where it names nobody.
it("names the people who may change this person's access", async () => {
  await show(["Ada Fiktiva", "Bruno Beispiel"]);
  expect(container.textContent).toContain("Ada Fiktiva and Bruno Beispiel can change this access.");

  await show([]);
  expect(container.textContent).toContain(i18n.t("access.panel.managedByAdministrators"));
});

const group = (groupId: string, name: string, projectId: string | null, membersManageable: boolean, memberIds: readonly string[] = [], removableMemberIds: readonly string[] = []): ListedGroup => ({
  groupId, name, parentId: null, projectId, system: null, grants: [], overrides: [], effective: [], fixed: [],
  memberIds, peopleIds: memberIds, manageable: membersManageable, membersManageable, removableMemberIds,
});
// Clara is in Contributors, which the viewer may take her out of, and in Historians, whose members
// the viewer may change but who ranks Clara above them there. Leads' members aren't the viewer's to change.
const GROUPS = [
  group("contributors", "Contributors", "fictional-project", true, [CLARA.userId], [CLARA.userId]),
  group("leads", "Fictional leads", "fictional-project", false),
  group("register", "Fictional register", null, true),
  group("readers", "Readers", "fictional-project", true),
  group("historians", "Fictional historians", null, true, [CLARA.userId]),
];
const WITH_GROUPS: AccessList = {
  ...LIST,
  groups: GROUPS,
  people: [{ userId: CLARA.userId, groupIds: ["contributors", "historians"], itemCurations: [], paths: [] }],
  namedGroups: new Map(GROUPS.map((listed) => [listed.groupId, listed])),
  namedPeople: new Map([[CLARA.userId, CLARA]]),
};
const ran = (): readonly string[] => vi.mocked(CHANGES.run).mock.calls.map(([change]) => change.done);
const buttonNamed = (name: string) => [...container.querySelectorAll("button")].find((button) => button.textContent === name || button.getAttribute("aria-label") === name);

// Spec: Johannes, 4 Nov ("why can'T i administer groups in the users direct card, i would expect i can add
// their permissions here or groups"; docs/sources/johannes-intent-2026-10-27-frontend.md). Rights come from
// groups only, so the card changes the person's groups: it offers every group the server says the viewer may
// put people into (`membersManageable`) that doesn't reach them yet, installation groups under their own
// heading, and takes them out of a group the server lists them as removable from.
it("puts the person into a group the viewer may manage, installation groups apart, and takes them out of one", async () => {
  await show([], WITH_GROUPS);

  const takeOut = [...container.querySelectorAll("button[aria-label]")].map((button) => button.getAttribute("aria-label"));
  expect(takeOut).toContain(i18n.t("access.takeOut", { name: "Clara Muster", group: "Contributors" }));
  expect(takeOut).not.toContain(i18n.t("access.takeOut", { name: "Clara Muster", group: "Fictional historians" }));

  await act(async () => { buttonNamed(i18n.t("access.panel.addToGroup"))?.click(); await Promise.resolve(); });
  const offered = [...container.querySelectorAll("[role=group]")].map((section) => ({
    heading: section.getAttribute("aria-label"),
    items: [...section.querySelectorAll("[role=menuitem]")].map((item) => item.textContent),
  }));
  expect(offered).toEqual([
    { heading: null, items: ["Readers"] },
    { heading: i18n.t("access.installationGroups"), items: ["Fictional register"] },
  ]);

  await act(async () => { buttonNamed("Fictional register")?.click(); await Promise.resolve(); });
  await act(async () => { buttonNamed(i18n.t("access.takeOut", { name: "Clara Muster", group: "Contributors" }))?.click(); await Promise.resolve(); });
  expect(ran()).toEqual([
    i18n.t("access.done.memberAdded", { name: "Clara Muster", group: "Fictional register" }),
    i18n.t("access.done.memberRemoved", { name: "Clara Muster", group: "Contributors" }),
  ]);
});

it("offers no group changes where the viewer may change no group's members", async () => {
  const unmanaged = GROUPS.map((listed) => ({ ...listed, membersManageable: false, removableMemberIds: [] }));
  await show([], { ...WITH_GROUPS, groups: unmanaged });

  expect(buttonNamed(i18n.t("access.panel.addToGroup"))).toBeUndefined();
  expect(container.querySelector(`button[aria-label^="${i18n.t("access.takeOut", { name: "Clara Muster", group: "" })}"]`)).toBeNull();
});
