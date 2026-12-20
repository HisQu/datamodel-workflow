// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it } from "vitest";
import { ALLOWED, refused } from "../../api/access/decisionFixtures";
import type { AccessRemedy, Decision } from "../../api/access/decisions";
import i18n from "../../i18n";
import BlockedState from "./BlockedState";

/** In the app every refusal shows inside a router; its ways on are the app's (features/access/requests/AccessRemedy.test.ts). */
const routed = (...[decision, opened]: [Decision, ReactNode?]) =>
  createElement(MemoryRouter, null, createElement(BlockedState, { decision }, opened));

const PROPOSE: AccessRemedy = {
  needs: "propose",
  holders: [
    { name: "Contributors", system: "contributors" },
    { name: "Administrators", system: "project_administrators" },
  ],
  deciders: ["Ada Fiktiva", "Bruno Beispiel"],
  canRequest: true,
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

const show = (remedy: AccessRemedy) =>
  act(async () => {
    root.render(routed(refused(remedy, "fictional-project")));
    await Promise.resolve();
    await Promise.resolve();
  });

// Spec: accounts.md GS-8 and redesign R3-5 (one component for a refusal): what a decision opens, such
// as a form or a page, shows in BlockedState's place once it is allowed; refused, the refusal stands
// in for it (permissions slice 4).
it("shows what the decision opens once it is allowed, and the refusal in its place", async () => {
  const opened = createElement("p", null, "The fictional import forms");
  await act(async () => {
    root.render(routed(ALLOWED, opened));
    await Promise.resolve();
  });
  expect(container.textContent).toBe("The fictional import forms");

  await act(async () => {
    root.render(routed(refused(PROPOSE, "fictional-project"), opened));
    await Promise.resolve();
  });
  expect(container.textContent).not.toContain("The fictional import forms");
  expect(container.textContent).toContain("You need “Propose changes”");
});

// Spec: accounts.md GS-8 and redesign R3-5 `blocked`: what is missing, the groups that have it and
// who can add one, as the remedy names them. Where the app supplies no ways on, as at sign-in, the
// refusal says its words only, with no Ask and no link (B1: reusable UI carries no request flow).
it("says what is missing, who has it and who can add one, and only that where no ways on are supplied", async () => {
  await show(PROPOSE);
  expect(container.textContent).toContain("You need “Propose changes”");
  expect(container.textContent).toContain(
    "Contributors and Administrators have it. Ada Fiktiva or Bruno Beispiel can add you.",
  );
  expect(container.querySelector("textarea, button, a")).toBeNull();
});

// Spec: walk 4 of 17 Nov, fault 2: a German refusal named DMW's own groups in English
// ("Contributors haben es"). DMW's own groups read in the reader's language (PV3-8), people's own
// groups by the name they gave them.
it("names DMW's own groups in the reader's language and people's own groups by their name", async () => {
  await i18n.changeLanguage("de");
  await show({ ...PROPOSE, holders: [...PROPOSE.holders, { name: "Seminar leads", system: null }] });
  const groups = new Intl.ListFormat("de", { type: "conjunction" }).format([
    i18n.t("access.systemGroups.contributors"),
    i18n.t("access.systemGroups.project_administrators"),
    "Seminar leads",
  ]);
  expect(container.textContent).toContain(i18n.t("refusals.blocked.haveIt", { groups }));
  expect(container.textContent).not.toContain("Contributors");
});

it("names an administrator where the remedy names nobody", async () => {
  await show({ needs: "create_projects", holders: [], deciders: [], canRequest: false });
  expect(container.textContent).toContain("You need “Create projects”");
  expect(container.textContent).toContain("An administrator can add you.");
});
