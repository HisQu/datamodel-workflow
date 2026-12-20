// @vitest-environment happy-dom
// Spec: IM-RULES (no repeated text; P-C: details on demand) and the orchestrator's shape of
// 31 Oct for the project's rules: who changed each rule last, when and why, folds into one
// "Rule history"; the rules still at the installation's defaults share one line, not one each.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import type { ProjectRuleChange, ProjectRules } from "../../../api/settingsApi";
import i18n from "../../../i18n";
import RuleHistory from "./RuleHistory";

const READERS: ListedGroup = {
  groupId: "fictional-readers",
  name: "Readers",
  parentId: null,
  projectId: "fictional-project",
  system: "readers",
  grants: [],
  overrides: [],
  effective: [],
  fixed: [],
  memberIds: [],
  peopleIds: [],
  manageable: false,
  membersManageable: false,
  removableMemberIds: [],
};
const REVIEWERS: ListedGroup = { ...READERS, groupId: "fictional-reviewers", name: "Reviewers", system: null };
const LIST: AccessList = {
  projectId: "fictional-project",
  revision: 1,
  groups: [READERS, REVIEWERS],
  people: [],
  includableGroupIds: [],
  givable: new Set(),
  itemKinds: [],
  namedGroups: new Map([READERS, REVIEWERS].map((group) => [group.groupId, group])),
  namedPeople: new Map(),
};
vi.mock("../../../api/access/accessApi", () => ({ readAccessList: vi.fn(() => Promise.resolve(LIST)) }));
vi.mock("../../projectContext", () => ({ useProjects: () => ({ projects: { status: "loaded", value: [] } }) }));

const RULES: ProjectRules = {
  mergeRules: { executable: { contributor: "never", projectAdministrator: "never" } },
  personalSkillsInSharedThreads: false,
  publishToResearchSpace: false,
  pinningProjects: null,
  installationMergesSystemChanges: true,
  newMemberGroup: null,
  largeBatchPilotAbove: null,
};
const created = "2026-10-31T09:52:00Z";
const ADA = { userId: "fictional-ada", displayName: "Ada Fiktiva" };
const change = (values: Partial<ProjectRuleChange>): ProjectRuleChange => ({
  actor: null,
  at: created,
  reason: "",
  before: null,
  after: RULES,
  groupNamesThen: new Map(),
  groupRemoved: false,
  ...values,
});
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

async function lines(lastChanges: Partial<Record<string, ProjectRuleChange>>): Promise<(string | null)[]> {
  await act(async () => {
    root.render(createElement(RuleHistory, { projectId: "fictional-project", lastChanges }));
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
  return [...container.querySelectorAll("details li")].map((line) => line.textContent);
}

// Walk 5 of 17 Nov: the retired new-member role and the rules the Rules tab hides show nowhere, and
// a rule reads by the one name the Rules tab gives it.
it("lists a reasoned change on its own and the rules still at the installation's defaults on one line", async () => {
  const shown = await lines({
    new_member_role: change({}),
    merge_rules: change({}),
    release_roles: change({ actor: ADA, at: "2026-10-31T10:00:00Z", reason: "Hidden rule." }),
    publish_to_researchspace: change({
      actor: ADA,
      at: "2026-10-31T11:00:00Z",
      reason: "Releases go out.",
      before: RULES,
      after: { ...RULES, publishToResearchSpace: true },
    }),
  });

  expect(container.querySelector("details summary")?.textContent).toBe("Rule history");
  expect(shown).toHaveLength(2);
  expect(shown[0]).toContain("Publish data releases to ResearchSpace: off → on · changed by Ada Fiktiva");
  expect(shown[0]).toContain("Releases go out.");
  expect(shown[1]).toMatch(
    /^The installation's defaults when the project was created \(.+\): Merging one's own changes$/,
  );
});

// Spec: the orchestrator, 18 Nov (walk 5, fault 8): History needs Manage people, so whoever may
// change the rules saw who changed one but not what. Rule history says each change "from → to"
// as History does, a group by its name then.
it("says each last change from its value before to its value after, as History does", async () => {
  await i18n.changeLanguage("de");
  const reviewers = { ...RULES, newMemberGroup: REVIEWERS.groupId };
  const named = new Map([[REVIEWERS.groupId, "Reviewers"]]);
  const chosen = await lines({
    new_member_group: change({
      actor: ADA,
      reason: "Newcomers review first.",
      before: RULES,
      after: reviewers,
      groupNamesThen: named,
    }),
  });
  const rule = i18n.t("projects.settings.rules.names.new_member_group");
  expect(chosen[0]).toContain(
    i18n.t("permissionHistory.ruleChanged", { rule, from: i18n.t("access.systemGroups.readers"), to: "Reviewers" }),
  );
  await i18n.changeLanguage("en");
});

// Spec: walk 8 of 19 Nov: once the group the rule names was deleted, its last change still read
// "Readers → Transcribers" beside a setting that said Readers. The server gives the group's removal
// as the rule's last change; the line says it, from the group to Readers, in the reader's language.
it("says the removal of the group new members joined as the rule's last change", async () => {
  await i18n.changeLanguage("de");
  const named = { ...RULES, newMemberGroup: "fictional-transcribers" };
  const shown = await lines({
    new_member_group: change({
      actor: ADA,
      at: "2026-11-19T09:00:00Z",
      before: named,
      after: RULES,
      groupNamesThen: new Map([["fictional-transcribers", "Transcribers"]]),
      groupRemoved: true,
    }),
  });
  const rule = i18n.t("projects.settings.rules.names.new_member_group");
  expect(shown).toHaveLength(1);
  expect(shown[0]).toContain(
    i18n.t("permissionHistory.ruleChanged", { rule, from: "Transcribers", to: i18n.t("access.systemGroups.readers") }),
  );
  expect(shown[0]).toContain("die Gruppe Transcribers wurde von Ada Fiktiva entfernt");
  await i18n.changeLanguage("en");
});
