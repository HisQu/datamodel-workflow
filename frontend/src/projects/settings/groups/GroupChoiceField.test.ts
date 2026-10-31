// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Group } from "../../../api/groupsApi";
import i18n from "../../../i18n";
import GroupChoiceField from "./GroupChoiceField";

const KEY_USERS: Group = { groupId: "g-approved", name: "Fictional key users", projectId: null, parentId: null };
const FORMER: Group = { groupId: "g-withdrawn", name: "Fictional former key users", projectId: null, parentId: null };
const OTHER: Group = { groupId: "g-other", name: "Fictional readers", projectId: null, parentId: null };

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

describe("GroupChoiceField for the server's keys (Q-SK-1)", () => {
  it("offers only approved groups, and shows a named group whose approval was withdrawn as without effect, to remove", async () => {
    const onChange = vi.fn();
    await act(async () => {
      root.render(createElement(GroupChoiceField, {
        legend: "Who may use the server's API keys",
        hint: "",
        none: "",
        groupIds: [FORMER.groupId],
        groups: [KEY_USERS, FORMER, OTHER],
        offered: new Set([KEY_USERS.groupId]),
        onChange,
      }));
      await Promise.resolve();
    });

    const labels = [...container.querySelectorAll("label")].map((label) => label.textContent);
    expect(labels).toEqual(["Fictional key users", "Fictional former key users: approval withdrawn, no effect; untick to remove"]);
    const withdrawn = container.querySelectorAll("input")[1];
    expect(withdrawn?.checked).toBe(true);

    await act(async () => { withdrawn?.click(); await Promise.resolve(); });

    expect(onChange).toHaveBeenLastCalledWith([]);
  });
});
