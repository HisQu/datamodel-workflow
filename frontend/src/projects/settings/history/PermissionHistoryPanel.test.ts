// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { readAccessList } from "../../../api/access/accessApi";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import { listPermissionHistory, type PermissionEvent } from "../../../api/permissionHistoryApi";
import type { ProjectRules } from "../../../api/settingsApi";
import i18n from "../../../i18n";
import { inChosenProject } from "../../projectContextFixture";
import PermissionHistoryPanel from "./PermissionHistoryPanel";

vi.mock("../../../api/access/accessApi", () => ({ readAccessList: vi.fn() }));
vi.mock("../../../api/permissionHistoryApi", () => ({ listPermissionHistory: vi.fn() }));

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
  memberIds: [],
  peopleIds: [],
  manageable: true,
  membersManageable: true,
  removableMemberIds: [],
};
const READERS: ListedGroup = { ...CONTRIBUTORS, groupId: "fictional-readers", name: "Readers", system: "readers" };
const SEMINAR: ListedGroup = { ...CONTRIBUTORS, groupId: "fictional-seminar", name: "Seminar group", system: null };
const LIST: AccessList = {
  projectId: "fictional-project",
  revision: 1,
  groups: [CONTRIBUTORS, READERS, SEMINAR],
  people: [],
  includableGroupIds: [],
  givable: new Set(),
  itemKinds: [],
  namedGroups: new Map([CONTRIBUTORS, READERS, SEMINAR].map((group) => [group.groupId, group])),
  namedPeople: new Map(),
};
const event = (groupId: string, name: string): PermissionEvent => ({
  eventId: `event-${groupId}`,
  change: "group_made",
  person: null,
  role: null,
  itemKind: null,
  itemId: null,
  actor: null,
  at: "2026-11-17T09:00:00Z",
  reconstructed: false,
  rules: null,
  reason: null,
  group: { groupId, name },
  curatedKinds: null,
  joinLinkId: null,
  newMembersJoinReaders: false,
});

const RULES: ProjectRules = {
  mergeRules: { executable: { contributor: "never", projectAdministrator: "never" } },
  personalSkillsInSharedThreads: false,
  publishToResearchSpace: false,
  pinningProjects: null,
  installationMergesSystemChanges: true,
  newMemberGroup: null,
  largeBatchPilotAbove: null,
};
const rulesEvent = (eventId: string, rules: NonNullable<PermissionEvent["rules"]>): PermissionEvent => ({
  ...event("none", ""),
  eventId,
  change: "project_settings_changed",
  group: null,
  rules,
});

async function render(
  events: readonly PermissionEvent[],
): Promise<{ container: HTMLElement; unmount: () => Promise<void> }> {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(readAccessList).mockResolvedValue(LIST);
  vi.mocked(listPermissionHistory).mockResolvedValue(events);
  const container = document.createElement("div");
  const root = createRoot(container);
  const page = inChosenProject(
    createElement(PermissionHistoryPanel, { projectId: "fictional-project" }),
    "fictional-project",
    new Map(),
  );
  await act(async () => {
    root.render(page);
    await Promise.resolve();
    await Promise.resolve();
  });
  return {
    container,
    unmount: async () => {
      await act(async () => {
        root.unmount();
        await Promise.resolve();
      });
      vi.unstubAllGlobals();
    },
  };
}

// Spec: walk 4 of 17 Nov, fault 2: the German history named DMW's own groups in English
// ("Gruppe Contributors") while the page calls them Mitwirkende. DMW's own groups read in the
// user's language (PV3-8, `groupNamer`); others by the name their record gave them then.
it("names DMW's own groups in the user's language and others as their records named them", async () => {
  await i18n.changeLanguage("de");
  const { container, unmount } = await render([
    event(CONTRIBUTORS.groupId, "Contributors"),
    event("fictional-seminar", "Seminar"),
  ]);

  expect([...container.querySelectorAll("li > p:first-child")].map((line) => line.textContent)).toEqual([
    i18n.t("permissionHistory.changes.group_made", { group: "Seminar" }),
    i18n.t("permissionHistory.changes.group_made", { group: i18n.t("access.systemGroups.contributors") }),
  ]);
  await unmount();
  await i18n.changeLanguage("en");
});

// Spec: walk 4 of 17 Nov, fault 1: the history said the new-member rule changed, not to what. A
// rules record names each changed rule's value before and after it, a group by its name at the
// record's time (DMW's own in the user's language); the project's first record has nothing
// before it and names only the value it set.
it("names each changed rule's value before and after, the first record only the value it set", async () => {
  const first = rulesEvent("first", {
    changed: ["new_member_group", "publish_to_researchspace"],
    reason: "",
    before: null,
    after: RULES,
    groupNamesThen: new Map(),
  });
  const changed = rulesEvent("changed", {
    changed: ["new_member_group", "publish_to_researchspace"],
    reason: "Seminar starts",
    before: RULES,
    after: { ...RULES, newMemberGroup: SEMINAR.groupId, publishToResearchSpace: true },
    groupNamesThen: new Map([[SEMINAR.groupId, "Seminar"]]),
  });
  const { container, unmount } = await render([first, changed]);

  // Walk 5 of 17 Nov, fault 5: each rule is named once, in its line, not in the headline too.
  expect([...container.querySelectorAll("li > p:first-child")].map((line) => line.textContent)).toEqual([
    i18n.t("permissionHistory.rulesChangedHeadline"),
    i18n.t("permissionHistory.rulesFromDefaults"),
  ]);
  const values = (index: number) =>
    [...container.querySelectorAll(":scope > ol > li")][index]?.querySelectorAll("ul > li") ?? [];
  const group = i18n.t("projects.settings.rules.names.new_member_group");
  const publish = i18n.t("projects.settings.rules.names.publish_to_researchspace");
  // In the one selection's order, as Rules › Rule history lists them (walk 6 of 17 Nov).
  expect([...values(0)].map((line) => line.textContent)).toEqual([
    i18n.t("permissionHistory.ruleChanged", {
      rule: publish,
      from: i18n.t("permissionHistory.ruleOff"),
      to: i18n.t("permissionHistory.ruleOn"),
    }),
    i18n.t("permissionHistory.ruleChanged", {
      rule: group,
      from: i18n.t("access.systemGroups.readers"),
      to: "Seminar",
    }),
  ]);
  expect([...values(1)].map((line) => line.textContent)).toEqual([
    i18n.t("permissionHistory.ruleSet", { rule: publish, to: i18n.t("permissionHistory.ruleOff") }),
    i18n.t("permissionHistory.ruleSet", { rule: group, to: i18n.t("access.systemGroups.readers") }),
  ]);
  await unmount();
});

// Spec: Sol's round of 17 Nov, P2: the history named on/off values of personal skills in shared
// Runs, a rule the Rules tab hides as unbuilt. The history names the values of the rules the
// screens show, one selection for both (`shownRules.ts`), and no others. Walk 6 of 17 Nov: an
// entry that changed only hidden rules showed a bare headline; it shows not at all, as Rules ›
// Rule history leaves that change out.
it("names no value of a rule the Rules tab hides, and no change of hidden rules alone", async () => {
  const hiddenOnly = rulesEvent("hidden-only", {
    changed: ["personal_skills_in_shared_threads"],
    reason: "Shared Threads use shared skills.",
    before: RULES,
    after: { ...RULES, personalSkillsInSharedThreads: true },
    groupNamesThen: new Map(),
  });
  const changed = rulesEvent("changed", {
    changed: ["personal_skills_in_shared_threads", "publish_to_researchspace"],
    reason: "Fictional.",
    before: RULES,
    after: { ...RULES, personalSkillsInSharedThreads: true, publishToResearchSpace: true },
    groupNamesThen: new Map(),
  });
  const { container, unmount } = await render([hiddenOnly, changed]);

  expect(container.querySelectorAll(":scope > ol > li")).toHaveLength(1);
  expect(container.textContent).not.toContain("Shared Threads use shared skills.");

  expect([...container.querySelectorAll("ul > li")].map((line) => line.textContent)).toEqual([
    i18n.t("permissionHistory.ruleChanged", {
      rule: i18n.t("projects.settings.rules.names.publish_to_researchspace"),
      from: i18n.t("permissionHistory.ruleOff"),
      to: i18n.t("permissionHistory.ruleOn"),
    }),
  ]);
  await unmount();
});

// Spec: every own-change row the Rules tab offers is named by the history too (one selection for
// both, `shownRules.ts`): a change of the merge rules names the rows it changed, each before and
// after, and no row that stayed or that the Rules tab hides.
it("names each changed own-change row before and after, and no unchanged or hidden row", async () => {
  const before: ProjectRules = {
    ...RULES,
    mergeRules: {
      ...RULES.mergeRules,
      data_model: { contributor: "only_when_alone", projectAdministrator: "only_when_alone" },
      corpus: { contributor: "allowed", projectAdministrator: "allowed" },
    },
  };
  const after: ProjectRules = {
    ...before,
    mergeRules: {
      ...before.mergeRules,
      data_model: { contributor: "allowed", projectAdministrator: "allowed" },
      corpus: { contributor: "never", projectAdministrator: "never" },
    },
  };
  const { container, unmount } = await render([
    rulesEvent("merge", { changed: ["merge_rules"], reason: "Fictional.", before, after, groupNamesThen: new Map() }),
  ]);

  const word = (value: string) => i18n.t(`projects.settings.secondCurator.${value}`);
  expect([...container.querySelectorAll("ul > li")].map((line) => line.textContent)).toEqual([
    i18n.t("permissionHistory.ruleChanged", {
      rule: i18n.t("projects.settings.rules.mergeRows.data_model"),
      from: word("only_when_alone"),
      to: word("allowed"),
    }),
  ]);
  await unmount();
});

// Spec: walk 5 of 17 Nov, fault 7: a join through a link read "… through a join link · by Bruno",
// crediting the link's maker with the join. The joiner is the subject; the maker is named as the
// link's maker, and the line credits nobody else.
it("names a join through a link by its joiner, the link by its maker", async () => {
  const joined: PermissionEvent = {
    ...event(CONTRIBUTORS.groupId, "Contributors"),
    eventId: "joined",
    change: "group_member_added",
    joinLinkId: "fictional-link",
    person: { userId: "fictional-nina", displayName: "Nina Neuling" },
    actor: { userId: "fictional-bruno", displayName: "Bruno Beispiel" },
  };
  const { container, unmount } = await render([joined]);

  const lines = [...container.querySelectorAll("li > p")].map((line) => line.textContent);
  expect(lines[0]).toBe(
    `Nina Neuling ${i18n.t("permissionHistory.joinedThroughLinkOf", { group: i18n.t("access.systemGroups.contributors"), maker: "Bruno Beispiel" })}`,
  );
  expect(lines[1]).not.toContain(i18n.t("permissionHistory.by", { name: "Bruno Beispiel" }));
  await unmount();
});

// Spec: walk 6 of 17 Nov, fault 1: deleting the group new members join left no trace in the
// History. The orchestrator, 18 Nov: the server derives it from the group's removal, which then
// says, in the reader's language, that new members join Readers from then on; another group's
// removal says nothing of it.
it("says at the removal of the group new members joined that they join Readers from then on", async () => {
  await i18n.changeLanguage("de");
  const removal = (groupId: string, name: string, joined: boolean): PermissionEvent => ({
    ...event(groupId, name),
    eventId: `removed-${groupId}`,
    change: "group_removed",
    newMembersJoinReaders: joined,
  });
  const { container, unmount } = await render([
    removal(SEMINAR.groupId, "Transcribers", true),
    removal("fictional-proofreaders", "Proofreaders", false),
  ]);

  const entries = [...container.querySelectorAll(":scope > ol > li")].map((entry) => entry.textContent);
  const joinReaders = i18n.t("permissionHistory.newMembersJoinReaders", {
    readers: i18n.t("access.systemGroups.readers"),
  });
  expect(entries.find((entry) => entry.includes("Transcribers"))).toContain(joinReaders);
  expect(entries.find((entry) => entry.includes("Proofreaders"))).not.toContain(joinReaders);
  await unmount();
  await i18n.changeLanguage("en");
});
