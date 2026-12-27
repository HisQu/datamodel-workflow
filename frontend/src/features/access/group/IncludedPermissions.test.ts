// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessList, Grant, GrantOverride, ListedGroup, Permission } from "../../../api/access/accessModel";
import i18n from "../../../i18n";
import type { AccessChanges } from "../changes/useAccessChanges";
import { groupNamer } from "../model/groupNames";
import IncludedPermissions from "./IncludedPermissions";

vi.mock("../../../api/access/accessApi", () => ({}));

const grant = (permission: Permission, itemKind: string | null = null): Grant => ({ permission, itemKind });
const override = (permission: Permission, choice: "on" | "off", itemKind: string | null = null): GrantOverride => ({
  permission,
  itemKind,
  override: choice,
});
// An installation group in a project: the installation gives View and Releases; here Curate is
// on for one kind and Releases off, so it gives View and Curate here.
const HISTORIANS: ListedGroup = {
  groupId: "fictional-historians",
  name: "Historians",
  parentId: null,
  projectId: null,
  system: null,
  grants: [grant("view"), grant("release")],
  overrides: [override("curate", "on", "artifact"), override("release", "off")],
  effective: [grant("view"), grant("curate", "artifact")],
  fixed: [],
  memberIds: [],
  peopleIds: [],
  manageable: true,
  membersManageable: false,
  removableMemberIds: [],
};
const LIST: AccessList = {
  projectId: "fictional-project",
  revision: 1,
  groups: [HISTORIANS],
  people: [],
  includableGroupIds: [],
  givable: new Set<Permission>(["view", "curate", "release"]),
  itemKinds: ["artifact", "capability_override"],
  namedGroups: new Map([[HISTORIANS.groupId, HISTORIANS]]),
  namedPeople: new Map(),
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

/** The mark beside a permission's three choices, as it shows. */
const markOf = (permission: Permission) => {
  const line = [...container.querySelectorAll("li")].find(
    (item) => item.querySelector("span[id]")?.textContent === i18n.t(`access.permissions.${permission}`),
  );
  return line?.querySelector("span[title]")?.firstChild?.textContent;
};

// Spec: an included group's mark shows what the group gives here, its installation's set with
// this project's choices applied, not the installation's own value (Sol critique round 2, D1).
it("marks what an included group gives here, after this project's choices", async () => {
  await act(async () => {
    root.render(
      createElement(IncludedPermissions, {
        projectId: "fictional-project",
        group: HISTORIANS,
        list: LIST,
        namer: groupNamer(i18n.t, LIST),
        changes: CHANGES,
      }),
    );
    await Promise.resolve();
  });

  expect(markOf("view")).toBe("✓");
  expect(markOf("curate")).toBe("✓");
  expect(markOf("release")).toBe("–");
});
