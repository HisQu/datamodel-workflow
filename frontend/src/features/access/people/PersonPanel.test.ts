// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readPersonPanel } from "../../../api/access/accessApi";
import type {
  AccessList,
  ListedGroup,
  PanelLine,
  PersonGroupChanges,
  PersonPanel as Panel,
} from "../../../api/access/accessModel";
import { ALLOWED } from "../../../api/access/decisionFixtures";
import i18n from "../../../i18n";
import type { AccessChanges } from "../changes/useAccessChanges";
import PersonPanel from "./PersonPanel";

vi.mock("../../../api/access/accessApi", () => ({ readPersonPanel: vi.fn() }));
vi.mock("../../../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));

const LIST: AccessList = {
  projectId: "fictional-project",
  revision: 1,
  groups: [],
  people: [],
  includableGroupIds: [],
  givable: new Set(),
  itemKinds: [],
  namedGroups: new Map(),
  namedPeople: new Map(),
};
const CLARA = {
  userId: "fictional-clara",
  displayName: "Clara Muster",
  email: "clara.muster@example.org",
  active: true,
};
const NO_CHANGES: PersonGroupChanges = { addable: [], removable: [], kept: new Map() };
const panel = (
  managers: Panel["managers"],
  groupChanges: PersonGroupChanges = NO_CHANGES,
  lines: readonly PanelLine[] = [],
): Panel => ({
  person: CLARA,
  lines,
  managers,
  namedGroups: new Map(),
  groupChanges,
  mayCurateItems: true,
});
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
  vi.clearAllMocks();
});

const render = (list: AccessList, key: string | number = 0) =>
  act(async () => {
    root.render(
      createElement(PersonPanel, {
        key,
        projectId: "fictional-project",
        userId: CLARA.userId,
        list,
        changes: CHANGES,
        managingCurators: ALLOWED,
        onClose: vi.fn(),
      }),
    );
    await Promise.resolve();
    await Promise.resolve();
  });
const show = async (
  managers: Panel["managers"],
  list: AccessList = LIST,
  groupChanges: PersonGroupChanges = NO_CHANGES,
) => {
  vi.mocked(readPersonPanel).mockResolvedValue(panel(managers, groupChanges));
  await render(list, managers.length);
};

const group = (
  groupId: string,
  name: string,
  projectId: string | null,
  memberIds: readonly string[] = [],
): ListedGroup => ({
  groupId,
  name,
  parentId: null,
  projectId,
  system: null,
  grants: [],
  overrides: [],
  effective: [],
  fixed: [],
  memberIds,
  peopleIds: memberIds,
  manageable: true,
  membersManageable: true,
  removableMemberIds: [],
});
const GROUPS = [
  group("keepers", "Fictional keepers", "fictional-project", [CLARA.userId]),
  group("contributors", "Contributors", "fictional-project", [CLARA.userId]),
  group("register", "Fictional register", null),
  group("readers", "Readers", "fictional-project"),
  group("historians", "Fictional historians", null, [CLARA.userId]),
];
const WITH_GROUPS: AccessList = {
  ...LIST,
  groups: GROUPS,
  people: [{ userId: CLARA.userId, groupIds: ["keepers", "contributors", "historians"], itemCurations: [], paths: [] }],
  namedGroups: new Map(GROUPS.map((listed) => [listed.groupId, listed])),
  namedPeople: new Map([[CLARA.userId, CLARA]]),
};
// What the server answers for the viewer and Clara: she may join Readers and the installation's
// register, leave Contributors, and stays in the keepers as their last active member.
const CLARAS_CHANGES: PersonGroupChanges = {
  addable: ["readers", "register"],
  removable: ["contributors"],
  kept: new Map([["keepers", "last_project_administrator"]]),
};
const ran = (): readonly string[] => vi.mocked(CHANGES.run).mock.calls.map(([change]) => change.done);
const buttonNamed = (name: string) =>
  [...container.querySelectorAll("button")].find(
    (button) => button.textContent === name || button.getAttribute("aria-label") === name,
  );
const takeOut = (group: string) => i18n.t("access.takeOut", { name: "Clara Muster", group });

// Spec: Sol critique C12 (21923ae51, PersonPanelBody.managers): the panel names the people who may
// change this person's access, not their groups; Administrators where it names nobody.
it("names the people who may change this person's access", async () => {
  await show(["Ada Fiktiva", "Bruno Beispiel"]);
  expect(container.textContent).toContain("Ada Fiktiva and Bruno Beispiel can change this access.");

  await show([]);
  expect(container.textContent).toContain(i18n.t("access.panel.managedByAdministrators"));
});

// Spec: Johannes, 4 Nov ("why can'T i administer groups in the users direct card, i would expect i can add
// their permissions here or groups"; docs/sources/johannes-intent-2026-10-27-frontend.md). Rights come from
// groups only, so the card changes the person's groups, exactly as the server answers for this person: the
// groups it may put them into (installation groups under their own heading), those it may take them out of,
// and those they stay in whoever asks, unavailable with why (F12; Sol r1 B1, B2).
it("changes the person's groups as the server answers for them, installation groups apart", async () => {
  await show([], WITH_GROUPS, CLARAS_CHANGES);

  expect(buttonNamed(takeOut("Contributors"))?.getAttribute("aria-disabled")).toBeNull();
  const kept = buttonNamed(takeOut("Fictional keepers"));
  expect(kept?.getAttribute("aria-disabled")).toBe("true");
  expect(document.getElementById(kept?.getAttribute("aria-describedby") ?? "")?.textContent).toBe(
    i18n.t("access.kept.last_project_administrator"),
  );
  expect(buttonNamed(takeOut("Fictional historians"))).toBeUndefined();

  await act(async () => {
    buttonNamed(i18n.t("access.panel.addToGroup"))?.click();
    await Promise.resolve();
  });
  const offered = [...container.querySelectorAll("[role=group]")].map((section) => ({
    heading: section.getAttribute("aria-label"),
    items: [...section.querySelectorAll("[role=menuitem]")].map((item) => item.textContent),
  }));
  expect(offered).toEqual([
    { heading: null, items: ["Readers"] },
    { heading: i18n.t("access.installationGroups"), items: ["Fictional register"] },
  ]);

  await act(async () => {
    buttonNamed("Fictional register")?.click();
    await Promise.resolve();
  });
  await act(async () => {
    buttonNamed(takeOut("Contributors"))?.click();
    await Promise.resolve();
  });
  await act(async () => {
    kept?.click();
    await Promise.resolve();
  });
  expect(ran()).toEqual([
    i18n.t("access.done.memberAdded", { name: "Clara Muster", group: "Fictional register" }),
    i18n.t("access.done.memberRemoved", { name: "Clara Muster", group: "Contributors" }),
  ]);
});

it("offers no group changes where the server answers none", async () => {
  await show([], WITH_GROUPS);

  expect(buttonNamed(i18n.t("access.panel.addToGroup"))).toBeUndefined();
  expect(container.querySelector(`button[aria-label^="${takeOut("")}"]`)).toBeNull();
});

const line = (allowed: boolean): PanelLine => ({
  grant: { permission: "release", itemKind: null },
  allowed,
  allowedBy: null,
  refusal: null,
  sources: [],
  withIt: [],
});

// Spec: redesign R3-2 "The access panel": a permission the person lacks shows the groups that have it, as every refusal
// names them, never as if one of them had given it to this person.
it("names the groups that have a permission the person lacks", async () => {
  vi.mocked(readPersonPanel).mockResolvedValueOnce(panel([], NO_CHANGES, [{ ...line(false), withIt: ["keepers"] }]));
  await render(WITH_GROUPS);
  expect(container.textContent).toContain("Make and publish data releasesFictional keepers have it.");
});

// Spec: a change of the person's groups is read back as a newer list (useAccessChanges); the panel then
// reads their access again, keeping what it shows until the answer comes (Sol r1, should).
it("reads the person's access again when a newer list follows a change", async () => {
  vi.mocked(readPersonPanel).mockResolvedValueOnce(panel([], NO_CHANGES, [line(false)]));
  await render(WITH_GROUPS);
  const release = i18n.t("access.permissions.release");
  expect(container.textContent).toContain(`${i18n.t("access.panel.no")} ${release}`);

  vi.mocked(readPersonPanel).mockResolvedValueOnce(panel([], NO_CHANGES, [line(true)]));
  await render({ ...WITH_GROUPS });

  expect(readPersonPanel).toHaveBeenCalledTimes(2);
  expect(container.textContent).toContain(`${i18n.t("access.panel.yes")} ${release}`);
});
