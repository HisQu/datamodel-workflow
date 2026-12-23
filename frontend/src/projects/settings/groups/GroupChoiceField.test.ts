// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Group } from "../../../api/groupsApi";
import i18n from "../../../i18n";
import GroupChoiceField from "./GroupChoiceField";

const HISTORIANS: Group = { groupId: "g-historians", name: "Fictional historians", projectId: null, parentId: null };
const STUDENTS: Group = {
  groupId: "g-students",
  name: "Fictional students",
  projectId: null,
  parentId: "g-historians",
};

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

// Spec: the groups new accounts join (installation settings, ST-1) name existing groups; a
// group removed since stays visible while chosen, so the setting can drop it.
describe("GroupChoiceField", () => {
  it("names each group by its path, and shows a chosen group that is gone so it can be removed", async () => {
    const onChange = vi.fn();
    await act(async () => {
      root.render(
        createElement(GroupChoiceField, {
          legend: "New accounts join",
          none: "",
          groupIds: ["g-gone", HISTORIANS.groupId],
          groups: [HISTORIANS, STUDENTS],
          onChange,
        }),
      );
      await Promise.resolve();
    });

    const labels = [...container.querySelectorAll("label")].map((label) => label.textContent);
    expect(labels).toEqual([
      "Fictional historians",
      "Fictional historians › Fictional students",
      i18n.t("access.removedGroup"),
    ]);
    const gone = container.querySelectorAll("input")[2];
    expect(gone?.checked).toBe(true);

    await act(async () => {
      gone?.click();
      await Promise.resolve();
    });

    expect(onChange).toHaveBeenLastCalledWith([HISTORIANS.groupId]);
  });
});
