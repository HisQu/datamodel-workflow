// @vitest-environment happy-dom
// Spec: IM-RULES (no repeated text; P-C: details on demand) and the orchestrator's shape of
// 31 Oct for the project's rules: who changed each rule last, when and why, folds into one
// "Rule history"; the rules still at the installation's defaults share one line, not one each.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import i18n from "../../../i18n";
import RuleHistory from "./RuleHistory";

const created = "2026-10-31T09:52:00Z";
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

it("lists a reasoned change on its own and the rules still at the installation's defaults on one line", async () => {
  const lastChanges = {
    new_member_role: { actor: null, at: created, reason: "" },
    merge_rules: { actor: null, at: created, reason: "" },
    release_roles: { actor: { userId: "fictional-ada", displayName: "Ada Fiktiva" }, at: "2026-10-31T11:00:00Z", reason: "Contributors release too." },
  };
  await act(async () => { root.render(createElement(RuleHistory, { lastChanges })); await Promise.resolve(); });

  expect(container.querySelector("details summary")?.textContent).toBe("Rule history");
  const lines = [...container.querySelectorAll("details li")].map((line) => line.textContent);
  expect(lines).toHaveLength(2);
  expect(lines[0]).toContain("Who may make data releases: changed by Ada Fiktiva");
  expect(lines[0]).toContain("Contributors release too.");
  expect(lines[1]).toMatch(/^The installation's defaults when the project was created \(.+\): Default group when adding people, Who may merge their own change$/);
});
