// @vitest-environment happy-dom
import { act, createElement, Fragment } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setGroupGrants } from "../../../api/access/accessApi";
import type { AccessList, Grant, ListedGroup, Permission } from "../../../api/access/accessModel";
import i18n from "../../../i18n";
import { useAccessChanges } from "../changes/useAccessChanges";
import { groupNamer } from "../model/groupNames";
import GroupPermissions from "./GroupPermissions";

vi.mock("../../../api/access/accessApi", () => ({ setGroupGrants: vi.fn(() => Promise.resolve()) }));

const grant = (permission: Permission): Grant => ({ permission, itemKind: null });
const CURATE_ARTIFACTS: Grant = { permission: "curate", itemKind: "artifact" };
const contributors = (grants: readonly Grant[]): ListedGroup => ({
  groupId: "fictional-contributors",
  name: "Contributors",
  parentId: null,
  projectId: "fictional-project",
  system: "contributors",
  grants,
  overrides: [],
  effective: grants,
  fixed: [],
  memberIds: [],
  peopleIds: [],
  manageable: true,
  membersManageable: true,
  removableMemberIds: [],
});
/** The project's list as the server reads it, a new object each time, as every read gives. */
const listWith = (
  givable: readonly Permission[],
  grants: readonly Grant[] = [grant("view"), grant("propose")],
): AccessList => {
  const group = contributors(grants);
  return {
    projectId: "fictional-project",
    revision: 1,
    groups: [group],
    people: [],
    includableGroupIds: [],
    givable: new Set(givable),
    itemKinds: ["artifact"],
    namedGroups: new Map([[group.groupId, group]]),
    namedPeople: new Map(),
  };
};

function Screen({ list }: { list: AccessList }) {
  const changes = useAccessChanges(() => undefined, list);
  const group = list.groups[0];
  if (group === undefined) return null;
  return createElement(
    Fragment,
    null,
    createElement(GroupPermissions, { group, list, namer: groupNamer(i18n.t, list), changes }),
    changes.feedback,
  );
}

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

/** Shows the list, or the list read again after a change. */
const show = (list: AccessList) =>
  act(async () => {
    root.render(createElement(Screen, { list }));
    await Promise.resolve();
  });
const switchFor = (permission: Permission) => {
  const label = [...container.querySelectorAll("span[id]")].find(
    (span) => span.textContent === i18n.t(`access.permissions.${permission}`),
  );
  return container.querySelector<HTMLButtonElement>(`button[role="switch"][aria-labelledby="${label?.id ?? ""}"]`);
};
const click = (button: HTMLButtonElement | null | undefined) =>
  act(async () => {
    button?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
const buttonNamed = (name: string) =>
  [...document.querySelectorAll("button")].find((button) => button.textContent === name);

// Spec: redesign R3-2 "Saving" (a grant applies at once, with Undo), accounts.md GS-4 (only
// what one may give; the server's keys with a reason) and PV3-1.
describe("a group's permission switches", () => {
  it("applies a switch at once, and Undo writes the set as it was", async () => {
    await show(listWith(["view", "propose", "release"]));

    await click(switchFor("release"));
    expect(setGroupGrants).toHaveBeenLastCalledWith(
      "fictional-contributors",
      [grant("view"), grant("propose"), grant("release")],
      null,
    );

    await show(listWith(["view", "propose", "release"], [grant("view"), grant("propose"), grant("release")]));
    await click(buttonNamed(i18n.t("access.undo")));
    expect(setGroupGrants).toHaveBeenLastCalledWith("fictional-contributors", [grant("view"), grant("propose")], null);
  });

  // Each change writes the group's whole set as shown, so a second one before the first is read
  // back would write the old set and take the first away (Sol round 4, R1).
  it("keeps every switch locked until the change is read back, then builds on it", async () => {
    await show(listWith(["view", "propose", "curate", "release"]));

    await click(switchFor("release"));
    expect(switchFor("curate")?.disabled).toBe(true);
    await click(switchFor("curate"));
    expect(setGroupGrants).toHaveBeenCalledOnce();

    await show(listWith(["view", "propose", "curate", "release"], [grant("view"), grant("propose"), grant("release")]));
    await click(switchFor("curate"));
    expect(setGroupGrants).toHaveBeenLastCalledWith(
      "fictional-contributors",
      [grant("view"), grant("propose"), CURATE_ARTIFACTS, grant("release")],
      null,
    );
  });

  it("asks why before switching on the server's keys, and sends the reason with it", async () => {
    await show(listWith(["view", "propose", "server_keys"]));

    await click(switchFor("server_keys"));
    expect(setGroupGrants).not.toHaveBeenCalled();
    const reason = document.querySelector<HTMLTextAreaElement>("textarea");
    await act(async () => {
      if (reason === null) return;
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(
        reason,
        "Fictional reviewers run the extraction",
      );
      reason.dispatchEvent(new Event("input", { bubbles: true }));
      await Promise.resolve();
    });
    await click(buttonNamed(i18n.t("access.reason.confirm")));

    expect(setGroupGrants).toHaveBeenCalledExactlyOnceWith(
      "fictional-contributors",
      [grant("view"), grant("propose"), grant("server_keys")],
      "Fictional reviewers run the extraction",
    );
  });

  it("locks what the viewer may not give", async () => {
    await show(listWith(["view", "propose"]));

    expect(switchFor("server_keys")?.disabled).toBe(true);
    expect(switchFor("release")?.disabled).toBe(true);
    expect(switchFor("propose")?.disabled).toBe(false);
  });
});
