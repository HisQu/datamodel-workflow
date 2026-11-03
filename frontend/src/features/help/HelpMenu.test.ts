// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import HelpMenu from "./HelpMenu";

const serverBuild = vi.hoisted(() => ({ readServerBuild: vi.fn<() => Promise<{ commit: string | null; startedAt: string }>>() }));
vi.mock("../../api/serverBuildApi", () => serverBuild);
// The help menu opens help as Personal preferences say; their defaults will do.
vi.mock("../profile/preferences/userPreferences", async () => {
  const { DEFAULT_USER_PREFERENCES } = await import("../../api/userPreferencesApi");
  return { useUserPreferences: () => ({ preferences: DEFAULT_USER_PREFERENCES }) };
});

const COMMIT = "92a99090d6fe8a030366adf85d74b55561927b7c";
let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  serverBuild.readServerBuild.mockReset();
});

async function openMenu(language: string) {
  await i18n.changeLanguage(language);
  await act(async () => {
    root.render(createElement(RouterProvider, { router: createMemoryRouter([{ path: "/", element: createElement(HelpMenu, { article: null }) }]) }));
    await Promise.resolve();
  });
  await act(async () => {
    (document.querySelector('[aria-haspopup="menu"]') as HTMLElement | null)?.click();
    for (let round = 0; round < 5; round += 1) await Promise.resolve();
  });
}

// Spec: F160 (decisions-frontend.md, decided 3 Nov 12:52; the orchestrator's option (a), 17:21):
// "how to know which version is deployed/running?" The help menu's last line names the deployed
// commit and when that server started; a server without a deploy's commit shows no line.
it.each([["en"], ["de"]])("names the deployed commit and its start in the help menu's last line (%s)", async (language) => {
  serverBuild.readServerBuild.mockResolvedValue({ commit: COMMIT, startedAt: "2026-11-03T10:48:00.000Z" });
  await openMenu(language);
  const menu = document.querySelector('[role="menu"]')?.parentElement;
  expect(menu?.textContent).toContain("DMW 92a99090");
  expect(menu?.lastElementChild?.textContent).toContain("92a99090");
});

it("shows no build line where the server names no deploy", async () => {
  serverBuild.readServerBuild.mockResolvedValue({ commit: null, startedAt: "2026-11-03T10:48:00.000Z" });
  await openMenu("en");
  expect(document.querySelector('[role="menu"]')?.parentElement?.textContent).not.toContain("DMW ");
});
