// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { readAccessList } from "../../../api/access/accessApi";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import { listPermissionHistory, type PermissionEvent } from "../../../api/permissionHistoryApi";
import i18n from "../../../i18n";
import PermissionHistoryPanel from "./PermissionHistoryPanel";

vi.mock("../../../api/access/accessApi", () => ({ readAccessList: vi.fn() }));
vi.mock("../../../api/permissionHistoryApi", () => ({ listPermissionHistory: vi.fn() }));

const CONTRIBUTORS: ListedGroup = {
  groupId: "fictional-contributors", name: "Contributors", parentId: null, projectId: "fictional-project", system: "contributors",
  grants: [], overrides: [], effective: [], fixed: [], memberIds: [], peopleIds: [], manageable: true, membersManageable: true, removableMemberIds: [],
};
const LIST: AccessList = {
  projectId: "fictional-project", revision: 1, groups: [CONTRIBUTORS], people: [], includableGroupIds: [], givable: new Set(), itemKinds: [],
  namedGroups: new Map([[CONTRIBUTORS.groupId, CONTRIBUTORS]]), namedPeople: new Map(),
};
const event = (groupId: string, name: string): PermissionEvent => ({
  eventId: `event-${groupId}`, change: "group_made", person: null, role: null, itemKind: null, itemId: null, actor: null,
  at: "2026-11-17T09:00:00Z", reconstructed: false, rules: null, reason: null, group: { groupId, name }, curatedKinds: null, joinLinkId: null,
});

// Spec: walk 4 of 17 Nov, fault 2: the German history named DMW's own groups in English
// ("Gruppe Contributors") while the page calls them Mitwirkende. DMW's own groups read in the
// user's language (PV3-8, `groupNamer`); others by the name their record gave them then.
it("names DMW's own groups in the user's language and others as their records named them", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("de");
  vi.mocked(readAccessList).mockResolvedValue(LIST);
  vi.mocked(listPermissionHistory).mockResolvedValue([event(CONTRIBUTORS.groupId, "Contributors"), event("fictional-seminar", "Seminar")]);
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => { root.render(createElement(PermissionHistoryPanel, { projectId: "fictional-project" })); await Promise.resolve(); await Promise.resolve(); });

  expect([...container.querySelectorAll("li > p:first-child")].map((line) => line.textContent)).toEqual([
    i18n.t("permissionHistory.changes.group_made", { group: "Seminar" }),
    i18n.t("permissionHistory.changes.group_made", { group: i18n.t("access.systemGroups.contributors") }),
  ]);
  await act(async () => { root.unmount(); await Promise.resolve(); });
  await i18n.changeLanguage("en");
  vi.unstubAllGlobals();
});
