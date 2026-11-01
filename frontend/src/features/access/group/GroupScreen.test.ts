// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessList, ListedGroup, SystemGroup } from "../../../api/access/accessModel";
import i18n from "../../../i18n";
import type { AccessChanges } from "../changes/useAccessChanges";
import { groupNamer } from "../model/groupNames";
import GroupScreen from "./GroupScreen";

vi.mock("../../../api/access/accessApi", () => ({ suggestGroupMembers: vi.fn() }));

const group = (groupId: string, system: SystemGroup | null): ListedGroup => ({
  groupId, name: groupId, parentId: null, projectId: "fictional-project", system,
  grants: [], overrides: [], effective: [], fixed: [], memberIds: [], peopleIds: [], manageable: true,
});
const GROUPS = [group("administrators", "project_administrators"), group("curators", "curators"), group("contributors", "contributors")];
const LIST: AccessList = {
  projectId: "fictional-project", revision: 1, groups: GROUPS, people: [], includableGroupIds: [], givable: new Set(), itemKinds: [],
  namedGroups: new Map(GROUPS.map((listed) => [listed.groupId, listed])), namedPeople: new Map(),
};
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
});

// Spec: a group's screen offers the same menu as its row in the list, with only what the viewer
// may do: a starter group can't be renamed or removed, but moves (Sol critique C13).
it("offers on a group's screen the moves its row offers, and no rename for DMW's own group", async () => {
  await act(async () => {
    const screen = createElement(GroupScreen, { list: LIST, groupId: "contributors", namer: groupNamer(i18n.t, LIST), changes: CHANGES, back: { path: "/access", label: "Access" }, removal: null });
    root.render(createElement(MemoryRouter, null, screen));
    await Promise.resolve();
  });
  const name = i18n.t("access.systemGroups.contributors");
  const trigger = container.querySelector<HTMLButtonElement>(`button[aria-label="${i18n.t("access.groupMenu", { group: name })}"]`);
  await act(async () => { trigger?.click(); await Promise.resolve(); });

  const items = [...container.querySelectorAll("[role=menuitem]")].map((item) => item.textContent);
  expect(items).toEqual([i18n.t("access.systemGroups.curators")]);
  expect(container.textContent).toContain(i18n.t("access.moveAbove"));
});
