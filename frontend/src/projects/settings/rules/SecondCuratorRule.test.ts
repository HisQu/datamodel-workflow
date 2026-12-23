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
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
});

const rowName = (kind: string) => i18n.t(`projects.settings.rules.mergeRows.${kind}`);
const show = (rule: MergeRule, onChange = vi.fn()) =>
  act(async () => {
    root.render(
      createElement(SecondCuratorRule, { label: rowName("executable"), explanation: "Fictional.", rule, onChange }),
    );
    await Promise.resolve();
  });
const labels = () => [...container.querySelectorAll("label")].map((label) => label.textContent);
const choose = async (label: string, value: string) => {
  const id = [...container.querySelectorAll("label")].find((element) => element.textContent === label)?.htmlFor;
  const control = id ? container.querySelector<HTMLSelectElement>(`#${CSS.escape(id)}`) : null;
  await act(async () => {
    if (control) {
      control.value = value;
      control.dispatchEvent(new Event("change", { bubbles: true }));
    }
    await Promise.resolve();
  });
};

const STRICT: MergeRule = { contributor: "only_when_alone", projectAdministrator: "only_when_alone" };
const ALLOWED: MergeRule = { contributor: "allowed", projectAdministrator: "allowed" };

// Spec: ADR-0028-D3 gives each kind of change its own self-merge row, and every row a merge reads
// applies (accounts.md ST-2), so the Rules tab offers each of them; rows no merge reads stay hidden
// (IM-PROJECTS: a control that cannot work is not offered). One choice per row while the
// stored columns agree, two only when they differ (redesign R3-2 "Own changes", revision 2's PV-1).
describe("the own-change rows", () => {
  it("offers every row a merge reads, in the server's order, and a choice changes only its row", async () => {
    const mergeRules = {
      editorial: ALLOWED,
      process: ALLOWED,
      data_model: STRICT,
      executable: STRICT,
      governance: STRICT,
      corpus: ALLOWED,
      knowledge_data: STRICT,
    };
    const rules: ProjectRules = {
      mergeRules,
      personalSkillsInSharedThreads: true,
      publishToResearchSpace: false,
      pinningProjects: null,
      installationMergesSystemChanges: true,
      newMemberGroup: null,
      largeBatchPilotAbove: null,
    };
    const onChange = vi.fn();
    await act(async () => {
      root.render(createElement(ProjectRulesFields, { rules, onChange }));
      await Promise.resolve();
    });

    const rows = ["process", "data_model", "executable", "governance"].map(rowName);
    expect(labels().filter((label) => rows.includes(label))).toEqual(rows);
    // editorial, corpus and knowledge_data have no choice of their own: these rows are the only ones.
    expect(container.querySelectorAll("select")).toHaveLength(rows.length);

    await choose(rowName("data_model"), "allowed");
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ mergeRules: { ...mergeRules, data_model: ALLOWED } }),
    );
  });

  it("is one choice while both authors' values agree, and the choice sets both", async () => {
    const onChange = vi.fn();
    await show(STRICT, onChange);
    expect(labels()).toEqual([rowName("executable")]);
    await choose(rowName("executable"), "never");
    expect(onChange).toHaveBeenCalledWith({ contributor: "never", projectAdministrator: "never" });
  });

  it("shows each value on its own when they differ, never merging them", async () => {
    await show({ contributor: "never", projectAdministrator: "allowed" });
    expect(labels()).toEqual([
      i18n.t("access.systemGroups.project_administrators"),
      i18n.t("projects.settings.rules.otherAuthors"),
    ]);
    expect([...container.querySelectorAll("select")].map((select) => select.value)).toEqual(["allowed", "never"]);
  });
});

// Spec: the follow-up of 14 Dec to the owner's 13:18/13:20 decision: a project lead sees which choice new projects
// start with, the one the installation sets (never a value of the screen's own), and each choice reads whole.
describe("the default choice", () => {
  const options = () => [...container.querySelectorAll("option")].map((option) => option.textContent);
  it("names the choice new projects start with as the default, and no other", async () => {
    await act(async () => {
      root.render(
        createElement(SecondCuratorRule, {
          label: rowName("governance"),
          explanation: "Fictional.",
          rule: STRICT,
          defaultRule: ALLOWED,
          onChange: vi.fn(),
        }),
      );
      await Promise.resolve();
    });
    const allowed = i18n.t("projects.settings.secondCurator.allowed");
    expect(options().filter((text) => text.endsWith("(default)"))).toEqual([
      i18n.t("projects.settings.rules.defaultChoice", { choice: allowed }),
    ]);
    expect(options()).toContain(i18n.t("projects.settings.secondCurator.never"));
  });

  it("marks none where no default is given, as on the installation's own page", async () => {
    await show(STRICT);
    expect(options().some((text) => text.includes("(default)"))).toBe(false);
  });
});
