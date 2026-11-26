// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { MergeRule, ProjectRules } from "../../../api/settingsApi";
import i18n from "../../../i18n";
import ProjectRulesFields from "./ProjectRulesFields";
import SecondCuratorRule from "./SecondCuratorRule";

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

const show = (rule: MergeRule, onChange = vi.fn()) => act(async () => { root.render(createElement(SecondCuratorRule, { label: i18n.t("projects.settings.rules.names.merge_rules"), rule, onChange })); await Promise.resolve(); });
const labels = () => [...container.querySelectorAll("label")].map((label) => label.textContent);

// Spec: the Rules tab shows the own-change rows that act, "Tools and skills with code need a
// second curator" and members' own routine process work (F-A); one choice while the stored
// columns agree, two only when they differ (redesign R3-2 "Own changes", revision 2's PV-1).
describe("the second-curator rule", () => {
  it("is one choice while both authors' values agree, and the choice sets both", async () => {
    const onChange = vi.fn();
    await show({ contributor: "only_when_alone", projectAdministrator: "only_when_alone" }, onChange);
    expect(labels()).toEqual([i18n.t("projects.settings.rules.names.merge_rules")]);

    const select = container.querySelector("select");
    await act(async () => {
      if (select) { select.value = "never"; select.dispatchEvent(new Event("change", { bubbles: true })); }
      await Promise.resolve();
    });
    expect(onChange).toHaveBeenCalledWith({ contributor: "never", projectAdministrator: "never" });
  });

  it("shows each value on its own when they differ, never merging them", async () => {
    await show({ contributor: "never", projectAdministrator: "allowed" });
    expect(labels()).toEqual([i18n.t("access.systemGroups.project_administrators"), i18n.t("projects.settings.rules.otherAuthors")]);
    expect([...container.querySelectorAll("select")].map((select) => select.value)).toEqual(["allowed", "never"]);
  });
});

describe("the Rules tab's own-change rows", () => {
  it("shows the routine-work row beside the tools row and changes only that row", async () => {
    const strict: MergeRule = { contributor: "only_when_alone", projectAdministrator: "only_when_alone" };
    const allowed: MergeRule = { contributor: "allowed", projectAdministrator: "allowed" };
    const rules = {
      mergeRules: { executable: strict, process: allowed }, personalSkillsInSharedThreads: true,
      publishToResearchSpace: false, pinningProjects: null, installationMergesSystemChanges: true, newMemberGroup: null,
    } as unknown as ProjectRules;
    const onChange = vi.fn();
    await act(async () => { root.render(createElement(ProjectRulesFields, { rules, onChange })); await Promise.resolve(); });
    const ownWork = i18n.t("projects.settings.rules.ownRoutineWork");
    expect(labels()).toContain(ownWork);
    const select = [...container.querySelectorAll("label")].find((label) => label.textContent === ownWork)?.htmlFor;
    const control = select ? container.querySelector<HTMLSelectElement>(`#${CSS.escape(select)}`) : null;
    await act(async () => {
      if (control) { control.value = "never"; control.dispatchEvent(new Event("change", { bubbles: true })); }
      await Promise.resolve();
    });
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({
      mergeRules: { executable: strict, process: { contributor: "never", projectAdministrator: "never" } },
    }));
  });
});
