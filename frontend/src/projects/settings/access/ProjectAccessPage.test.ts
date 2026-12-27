// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readAccessList, suggestGroupMembers } from "../../../api/access/accessApi";
import type { AccessList, ListedGroup, SystemGroup } from "../../../api/access/accessModel";
import type { Decision } from "../../../api/access/decisions";
import { listGivers, listInvitationGroups } from "../../../api/groupsApi";
import { invite, listOpenInvitations } from "../../../api/invitationsApi";
import type { PermittedAction } from "../../../api/permittedActions";
import i18n from "../../../i18n";
import { TYPING_PAUSE_MILLISECONDS } from "../../../shared/loading/afterTypingPause";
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
  namedPeople: new Map([
    ["dora", { userId: "dora", displayName: "Dora Fiktiv", email: "dora@example.org", active: true }],
  ]),
};

vi.mock("../../../api/access/accessApi", () => ({
  readAccessList: vi.fn(() => Promise.resolve(LIST)),
  readPersonPanel: vi.fn(() => new Promise(() => undefined)),
  suggestGroupMembers: vi.fn(),
}));
vi.mock("../../../api/groupsApi", () => ({
  listInvitationGroups: vi.fn(() => Promise.resolve([])),
  listGivers: vi.fn(() => Promise.resolve([])),
}));
vi.mock("../../../api/invitationsApi", async (original) => ({
  ...(await original()),
  listOpenInvitations: vi.fn(() => Promise.resolve([])),
  invite: vi.fn(),
}));
vi.mock("../../../api/joinLinksApi", async (original) => ({
  ...(await original()),
  listJoinLinks: vi.fn(() => Promise.resolve([])),
}));
vi.mock("../../../api/access/accessRequestsApi", () => ({
  listRequestsToDecide: vi.fn(() => Promise.resolve([])),
  listWaitingScopes: vi.fn(() => Promise.resolve([])),
}));
vi.mock("../../../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));
/** The project's rule `new_member_group`, and the viewer's decisions on the project, as each test sets them. */
let newMemberGroup: string | null = null;
let decisions = new Map<PermittedAction, Decision>();
vi.mock("../projectSettingsContext", () => ({
  useProjectSettings: () => ({
    overview: { project: { projectId: "fictional-project", name: "Fictional register" }, decisions },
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
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  newMemberGroup = null;
  decisions = new Map();
  vi.resetAllMocks();
});

async function open(address: string) {
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        { initialEntries: [address] },
        createElement(
          Routes,
          null,
          createElement(Route, { path: "/access", element: createElement(ProjectAccessPage) }),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
}
const pressed = () =>
  [...container.querySelectorAll("button[aria-pressed]")]
    .filter((button) => button.getAttribute("aria-pressed") === "true")
    .map((button) => button.textContent);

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

// Spec: accounts.md, "List / revoke invitations | project or installation": the project's open
// invitations are for whoever manages its people, as its list says; nobody else's page asks for them.
it("asks for the project's open invitations only for someone who manages its people", async () => {
  await open("/access");
  expect(listOpenInvitations).not.toHaveBeenCalled();
  vi.mocked(readAccessList).mockResolvedValueOnce({ ...LIST, revision: 2, givable: new Set(["view"]) });
  vi.mocked(listOpenInvitations).mockResolvedValue([]);
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  root = createRoot(container);
  await open("/access");
  expect(listOpenInvitations).toHaveBeenCalledWith("fictional-project", expect.any(AbortSignal));
});

const group = (
  groupId: string,
  name: string,
  projectId: string | null,
  membersManageable: boolean,
  system: SystemGroup | null = null,
): ListedGroup => ({
  groupId,
  name,
  parentId: null,
  projectId,
  system,
  grants: [],
  overrides: [],
  effective: [],
  fixed: [],
  memberIds: [],
  peopleIds: [],
  manageable: true,
  membersManageable,
  removableMemberIds: [],
});

// Spec: Johannes, 4 Nov, on adding people to an included installation group (docs/sources/johannes-intent-2026-10-27-frontend.md):
// "Add people" offers every group of the list the server says the viewer may put people into (`membersManageable`),
// the included installation groups among them under their own heading; whatever the viewer may switch on here.
it("offers in Add people the installation groups the viewer may put people into", async () => {
  const groups = [
    group("register", "Fictional register", null, true),
    group("leads", "Fictional leads", "fictional-project", false),
    group("helpers", "Fictional helpers", "fictional-project", true),
  ];
  vi.mocked(readAccessList).mockResolvedValueOnce({
    ...LIST,
    groups,
    namedGroups: new Map(groups.map((listed) => [listed.groupId, listed])),
  });
  vi.mocked(listInvitationGroups).mockResolvedValue(offeredInInvitations(groups.slice(2)));
  await open("/access");
  await openAddPeople();

  const select = container.querySelector("select");
  const options = [...(select?.querySelectorAll("option") ?? [])].map((option) => ({
    name: option.textContent,
    heading: option.closest("optgroup")?.label ?? null,
  }));
  expect(options).toEqual([
    { name: "Fictional helpers", heading: null },
    { name: "Fictional register", heading: i18n.t("access.installationGroups") },
  ]);
});

async function openAddPeople() {
  const add = [...container.querySelectorAll("button")].find(
    (button) => button.textContent === i18n.t("access.addPeople"),
  );
  await act(async () => {
    add?.click();
    await new Promise((resolve) => {
      setTimeout(resolve, 0);
    });
  });
}
const servedWith = (groups: readonly ListedGroup[]): AccessList => ({
  ...LIST,
  groups,
  namedGroups: new Map(groups.map((listed) => [listed.groupId, listed])),
});
const offeredInInvitations = (groups: readonly ListedGroup[]) =>
  groups.map(({ groupId, name, projectId, parentId }) => ({ groupId, name, projectId, parentId }));
const chosenInAddPeople = () => container.querySelector("select")?.selectedOptions[0]?.textContent;

// Spec: Johannes, 17 Nov 09:07: "join links being reader by default makese sense b4 any
// adjustments"; accounts.md GS-5: one rule, the group new members join, presets Add people as it
// presets a new join link.
it("starts Add people at the project's Readers until the project chooses another group for new members", async () => {
  const groups = [
    group("helpers", "Fictional helpers", "fictional-project", true),
    group("readers", "Readers", "fictional-project", true, "readers"),
  ];
  const served = servedWith(groups);
  const chosen = chosenInAddPeople;
  vi.mocked(listInvitationGroups).mockResolvedValue(offeredInInvitations(groups));

  vi.mocked(readAccessList).mockResolvedValueOnce(served);
  await open("/access");
  await openAddPeople();
  expect(chosen()).toBe(i18n.t("access.systemGroups.readers"));

  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  root = createRoot(container);
  newMemberGroup = "helpers";
  vi.mocked(readAccessList).mockResolvedValueOnce(served);
  await open("/access");
  await openAddPeople();
  expect(chosen()).toBe("Fictional helpers");
});

// Spec: Sol's round on b7ef5eb7f, P2 2: Add people starts only at a group its maker may give a
// newcomer, as the server says for a join link (GS-4): a lower group that gives Release, which
// the maker lacks, is not preset though it is the project's new-member group.
it("starts Add people at the least powerful group the maker may give where the project's new-member group is not one", async () => {
  const groups = [
    group("helpers", "Fictional helpers", "fictional-project", true),
    group("releasers", "Fictional releasers", "fictional-project", true),
  ];
  newMemberGroup = "releasers";
  vi.mocked(readAccessList).mockResolvedValueOnce(servedWith(groups));
  vi.mocked(listInvitationGroups).mockResolvedValue(offeredInInvitations(groups.slice(0, 1)));
  await open("/access");
  await openAddPeople();

  expect(chosenInAddPeople()).toBe("Fictional helpers");
  // Walk 5 of 17 Nov, fault 3: the fallback was silent. One line says why it starts elsewhere.
  expect(container.textContent).toContain(
    i18n.t("access.newMembers.startsElsewhere", { group: "Fictional releasers", start: "Fictional helpers" }),
  );
});

// Spec: Sol's round on b7ef5eb7f, P2 1: Change rules is its own permission, apart from Manage
// people. Whoever may change the rule may change it here without managing people; whoever may
// not sees it as it stands (accounts.md GS-8: the decision is shown, not used to hide).
it("lets whoever may change the project's rules change its new-member group, though they may not manage its people", async () => {
  const groups = [group("readers", "Readers", "fictional-project", false, "readers")];
  const allowed: Decision = { refusal: null, concern: null, remedy: null, projectId: "fictional-project" };
  vi.mocked(readAccessList).mockResolvedValueOnce(servedWith(groups));
  await open("/access");
  expect(container.textContent).toContain(i18n.t("access.newMembers.title"));
  expect(container.querySelector("select")).toBeNull();

  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  root = createRoot(container);
  decisions = new Map([["manage_project_settings", allowed]]);
  vi.mocked(readAccessList).mockResolvedValueOnce(servedWith(groups));
  await open("/access");
  expect(container.textContent).toContain(i18n.t("access.newMembers.title"));
  expect(container.querySelector("select")?.selectedOptions[0]?.textContent).toBe(
    i18n.t("access.systemGroups.readers"),
  );
});

// Spec: walk 5 of 17 Nov, fault 1: Add people offered by rank a group its maker may not give
// (Transcribers, for Selma), and the server refused it once chosen. It offers the groups the
// server says the maker may give, as a new join link does.
it("offers in Add people only groups the maker may give", async () => {
  const groups = [
    group("transcribers", "Fictional transcribers", "fictional-project", true),
    group("helpers", "Fictional helpers", "fictional-project", true),
  ];
  vi.mocked(readAccessList).mockResolvedValueOnce(servedWith(groups));
  vi.mocked(listInvitationGroups).mockResolvedValue(offeredInInvitations(groups.slice(1)));
  await open("/access");
  await openAddPeople();
  expect(
    [...(container.querySelector("select")?.querySelectorAll("option") ?? [])].map((option) => option.textContent),
  ).toEqual(["Fictional helpers"]);
});

// Spec: walk 6 of 17 Nov, fault 3: Selma's Add people, a primary button, opened only to "There is
// no group here you may give", which named nobody; New join link led to "no groups" alike. Both
// show as unavailable, saying so and who may add people, as the server names them.
it("offers neither Add people nor a new join link to someone who may give no group, and says who may", async () => {
  const groups = [group("transcribers", "Fictional transcribers", "fictional-project", true)];
  decisions = new Map([
    ["manage_members", { refusal: null, concern: null, remedy: null, projectId: "fictional-project" }],
  ]);
  vi.mocked(readAccessList).mockResolvedValueOnce({ ...servedWith(groups), givable: new Set(["view"]) });
  vi.mocked(listInvitationGroups).mockResolvedValue([]);
  vi.mocked(listGivers).mockResolvedValue(["Bruno Beispiel"]);
  await open("/access");
  await act(async () => {
    await new Promise((resolve) => {
      setTimeout(resolve, 0);
    });
  });

  const reason = `${i18n.t("access.addPeopleNoGroup")} ${i18n.t("access.givers", { count: 1, names: "Bruno Beispiel" })}`;
  for (const label of [i18n.t("access.addPeople"), i18n.t("access.joinLinks.new")]) {
    const button = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
    expect(button?.getAttribute("aria-disabled")).toBe("true");
    expect(container.querySelector(`#${CSS.escape(button?.getAttribute("aria-describedby") ?? "")}`)?.textContent).toBe(
      reason,
    );
  }
  // Walk 7 of 18 Nov: only a hover or focus said it, a touch screen nothing. The page says it once,
  // as its other refusals lay out; no request opens a group to give, so it offers none.
  const said = (text: string) => [...container.querySelectorAll("p")].filter((line) => line.textContent === text);
  expect(said(i18n.t("access.addPeopleNoGroup"))).toHaveLength(1);
  expect(said(i18n.t("access.givers", { count: 1, names: "Bruno Beispiel" }))).toHaveLength(1);
  expect(
    [...container.querySelectorAll("button")].some((button) => button.textContent === i18n.t("refusals.blocked.ask")),
  ).toBe(false);
  await openAddPeople();
  expect(container.querySelector("select")).toBeNull();
});

// Spec: walk 6 of 17 Nov, fault 1: deleting the group new members join said only that its members
// lose what it gives. Where it is that group, the confirmation says new members join Readers then.
it("says, deleting the group new members join, that they join Readers then", async () => {
  const groups = [group("seminar", "Fictional seminar", "fictional-project", true)];
  newMemberGroup = "seminar";
  vi.mocked(readAccessList).mockResolvedValueOnce(servedWith(groups));
  await open("/access");
  const menu = container.querySelector<HTMLButtonElement>(
    `button[aria-label="${i18n.t("access.groupMenu", { group: "Fictional seminar" })}"]`,
  );
  await act(async () => {
    menu?.click();
    await Promise.resolve();
  });
  const remove = [...document.querySelectorAll<HTMLElement>("[role=menuitem]")].find(
    (item) => item.textContent === i18n.t("access.delete"),
  );
  await act(async () => {
    remove?.click();
    await Promise.resolve();
  });

  expect(document.body.textContent).toContain(
    i18n.t("access.deleteNewMemberGroup", { readers: i18n.t("access.systemGroups.readers") }),
  );
});

// Spec: Sol's fix check on 846410e45: with nothing preset, the select showed the first group while
// none was chosen, the name field asked about an empty group, and with one group nobody could be
// added. What the select shows is the group chosen: none, said so, until the person picks one.
it.each([
  ["refuses to say which groups the viewer may give", () => Promise.reject(new TypeError("Fictional network failure"))],
])("lets Add people choose its only group where the server %s", async (_, answer) => {
  const groups = [group("helpers", "Fictional helpers", "fictional-project", true)];
  vi.mocked(readAccessList).mockResolvedValueOnce(servedWith(groups));
  vi.mocked(listInvitationGroups).mockImplementation(answer);
  await open("/access");
  await openAddPeople();

  const select = container.querySelector("select");
  expect(select?.selectedOptions[0]?.textContent).toBe(i18n.t("projects.members.add.noGroup"));
  expect(container.querySelector("form input")).toBeNull();
  expect(container.textContent).toContain(i18n.t("projects.members.add.groupFirst"));
  await act(async () => {
    if (select === null) return;
    select.value = "helpers";
    select.dispatchEvent(new Event("change", { bubbles: true }));
    await Promise.resolve();
  });
  expect(container.querySelector("select")?.selectedOptions[0]?.textContent).toBe("Fictional helpers");
  expect(container.querySelector("form input")).not.toBeNull();
  expect(container.textContent).toContain(i18n.t("projects.members.add.help"));
});

// Spec: accounts.md, "List / revoke invitations": an invitation sent from the page shows among the
// project's open ones at once.
it("lists an invitation as open once it was sent from the page", async () => {
  const groups = [group("readers", "Readers", "fictional-project", true, "readers")];
  vi.mocked(readAccessList).mockResolvedValueOnce({ ...servedWith(groups), givable: new Set(["view"]) });
  vi.mocked(listInvitationGroups).mockResolvedValue(offeredInInvitations(groups));
  vi.mocked(suggestGroupMembers).mockResolvedValue([]);
  vi.mocked(invite).mockImplementation((request) => {
    const sent = { invitationId: "new", email: request.email, expiresAt: "2026-12-30T09:00:00Z" };
    vi.mocked(listOpenInvitations).mockResolvedValue([
      {
        ...sent,
        accountRole: "member",
        state: "pending",
        invitedBy: "Hal Fiktiv",
        projectName: "Fictional register",
        groupIds: request.groups,
        groupNames: ["Readers"],
        revocable: true,
      },
    ]);
    return Promise.resolve({ ...sent, acceptanceToken: "fictional-token" });
  });
  await open("/access");
  expect(container.textContent).not.toContain("Open invitations");
  await openAddPeople();
  const field = container.querySelector<HTMLInputElement>("form input[role=combobox]");
  vi.useFakeTimers();
  await act(async () => {
    if (field !== null)
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, "bo@example.org");
    field?.dispatchEvent(new Event("input", { bubbles: true }));
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
  });
  await act(async () => {
    field?.form?.requestSubmit();
    await vi.runAllTimersAsync();
  });
  vi.useRealTimers();
  const listed = [...container.querySelectorAll("li")].find((row) => row.textContent.includes("bo@example.org"));
  expect(listed?.textContent).toContain("joins Readers · Invited by Hal Fiktiv");
});
