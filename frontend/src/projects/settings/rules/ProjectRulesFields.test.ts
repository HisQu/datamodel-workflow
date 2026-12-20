// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ProjectRules } from "../../../api/settingsApi";
import i18n from "../../../i18n";
import ProjectRulesFields from "./ProjectRulesFields";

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

const OFF: ProjectRules = {
  mergeRules: {},
  personalSkillsInSharedThreads: false,
  publishToResearchSpace: false,
  pinningProjects: null,
  installationMergesSystemChanges: true,
  newMemberGroup: null,
  largeBatchPilotAbove: null,
};
const ruleName = () => i18n.t("projects.settings.rules.names.large_batch_pilot_above");
const render = (
  rules: ProjectRules,
  props: { largeBatchPilotAboveWhenOn?: number; onChange?: (rules: ProjectRules) => void },
) =>
  act(async () => {
    root.render(createElement(ProjectRulesFields, { rules, ...props }));
    await Promise.resolve();
  });
const largeBatchSwitch = () =>
  [...container.querySelectorAll("label")].find((label) => label.textContent === ruleName())?.querySelector("input") ??
  null;

// Spec: a batch limit is an opt-in project setting, off by default (the owner's standing product word); a project
// that switches it on gets the number the server says (R10), and switching it off clears it.
describe("the large-batch rule", () => {
  it("switches on to the server's number and off to none", async () => {
    const onChange = vi.fn();
    await render(OFF, { largeBatchPilotAboveWhenOn: 7, onChange });
    const toggle = largeBatchSwitch();
    expect(toggle?.checked).toBe(false);
    await act(async () => {
      toggle?.click();
      await Promise.resolve();
    });
    expect(onChange).toHaveBeenLastCalledWith({ ...OFF, largeBatchPilotAbove: 7 });

    await render({ ...OFF, largeBatchPilotAbove: 7 }, { largeBatchPilotAboveWhenOn: 7, onChange });
    expect(largeBatchSwitch()?.checked).toBe(true);
    await act(async () => {
      largeBatchSwitch()?.click();
      await Promise.resolve();
    });
    expect(onChange).toHaveBeenLastCalledWith(OFF);
  });

  it("is not offered where the server's number is not given, as for the installation's defaults, and keeps its value", async () => {
    const onChange = vi.fn();
    const on = { ...OFF, largeBatchPilotAbove: 9 };
    await render(on, { onChange });
    expect(largeBatchSwitch()).toBeNull();
    const publish = [...container.querySelectorAll("label")]
      .find((label) => label.textContent === i18n.t("projects.settings.rules.names.publish_to_researchspace"))
      ?.querySelector("input");
    await act(async () => {
      publish?.click();
      await Promise.resolve();
    });
    expect(onChange).toHaveBeenLastCalledWith({ ...on, publishToResearchSpace: true });
  });
});
