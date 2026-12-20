// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { allowing, refused } from "../../api/access/decisionFixtures";
import type { AccessRefusal, Decision } from "../../api/access/decisions";
import type { PermittedAction } from "../../api/permittedActions";
import i18n from "../../i18n";
import AdministrationLayout from "./AdministrationLayout";

const fixture = vi.hoisted(() => ({ permitted: new Set<string>() }));
/** As module A serves them: every installation action, the ones not permitted refused with what would open them. */
function decisions() {
  const refusedHere: [PermittedAction, Decision<AccessRefusal>][] = [
    ["manage_installation", refused({ needs: "change_installation", holders: [], deciders: [], canRequest: false })],
  ];
  return new Map([
    ...refusedHere.filter(([action]) => !fixture.permitted.has(action)),
    ...allowing([...fixture.permitted] as PermittedAction[]),
  ]);
}
const titles = vi.hoisted(() => [] as unknown[]);
vi.mock("../../shell/workspace", () => ({
  useTabTitle: (shows: unknown) => {
    titles.push(shows);
  },
}));
vi.mock("../../session/sessionContext", () => ({
  useSession: () => ({
    session: { status: "signedIn", session: { account: { displayName: "Ada Fictional" }, decisions: decisions() } },
  }),
}));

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

async function open(path: string) {
  const page = createElement("p", null, "The page itself");
  await act(async () => {
    // A router of its own per address: a router keeps the address it started with.
    root.render(
      createElement(
        MemoryRouter,
        { key: path, initialEntries: [path] },
        createElement(
          Routes,
          null,
          createElement(
            Route,
            { element: createElement(AdministrationLayout) },
            createElement(Route, { path: "/administration/*", element: page }),
          ),
        ),
      ),
    );
    await Promise.resolve();
  });
}
const tabs = () => [...container.querySelectorAll("nav a")].map((link) => link.textContent);

// Spec: Administration admits anyone holding one of its installation permissions and shows
// each page by the permission its screens need (accounts.md GS-2; Sol round 4, R2).
it("lets someone who manages accounts use Accounts and Groups, and nothing that needs another permission", async () => {
  fixture.permitted = new Set(["manage_accounts"]);
  await open("/administration/groups/fictional-historians");
  expect(tabs()).toEqual(["Accounts", "Groups"]);
  expect(container.textContent).toContain("The page itself");

  // Opened by its address, a page whose permission one lacks says what is missing (GS-8), not that
  // only administrators come in: this person does come in.
  await open("/administration/installation");
  expect(container.textContent).not.toContain("The page itself");
  expect(container.textContent).not.toContain(i18n.t("administration.onlyAdministrators"));
  expect(container.textContent).toContain("You need “Change installation settings”");
  expect(tabs()).toEqual(["Accounts", "Groups"]);
});

// Spec: IM-SHELL "Tab titles name what the tab shows" and finding C6 (permissions slice 4, 2 Nov): Administration's
// tab kept its section's name, "Projects", beside the project list's tab; it is named after the area instead.
it("names its tab Administration", async () => {
  fixture.permitted = new Set(["manage_accounts"]);
  titles.length = 0;
  await open("/administration/accounts");
  expect(titles).toContainEqual({ kind: "other", name: "Administration" });
});

it("keeps Administration closed without an installation permission", async () => {
  fixture.permitted = new Set(["create_project"]);
  await open("/administration/accounts");
  expect(container.textContent).not.toContain("The page itself");
});
