// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import HelpMenu from "./HelpMenu";

const serverBuild = vi.hoisted(() => ({
  readServerBuild: vi.fn<() => Promise<{ commit: string | null; startedAt: string }>>(),
}));
vi.mock("../../api/serverBuildApi", () => serverBuild);
// How help opens is not this test's question.
vi.mock("./opening/helpOpening", () => ({ useHelpOpener: () => ({ open: vi.fn() }) }));

const COMMIT = "92a99090d6fe8a030366adf85d74b55561927b7c";
let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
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
  serverBuild.readServerBuild.mockReset();
});

const STARTED = "2026-11-03T10:48:00.000Z";

async function render(language: string) {
  await i18n.changeLanguage(language);
  await act(async () => {
    root.render(
      createElement(RouterProvider, {
        router: createMemoryRouter([{ path: "/", element: createElement(HelpMenu, { article: null }) }]),
      }),
    );
    await Promise.resolve();
  });
}

/** Opens Help, or closes it when open. */
async function clickHelp() {
  await act(async () => {
    document.querySelector<HTMLElement>('[aria-haspopup="menu"]')?.click();
    for (let round = 0; round < 5; round += 1) await Promise.resolve();
  });
}

/** What the open menu shows after its items. */
function lastLine() {
  const items = document.querySelector('[role="menu"]');
  return items?.parentElement?.lastElementChild === items ? null : (items?.parentElement?.lastElementChild ?? null);
}

// Spec: F160 (decisions-frontend.md, decided 3 Nov 12:52; the orchestrator's option (a), 17:21):
// "how to know which version is deployed/running?" The help menu's last line names the deployed
// commit, shortened as DMW shows Git objects with the full one on hover, and when that server
// started; a server without a deploy's commit shows no line.
it.each([["en"], ["de"]])(
  "names the deployed commit and its start in the help menu's last line (%s)",
  async (language) => {
    serverBuild.readServerBuild.mockResolvedValue({ commit: COMMIT, startedAt: STARTED });
    await render(language);
    await clickHelp();
    expect(lastLine()?.textContent).toBe(`DMW 92a9909 · ${formatDateTime(STARTED, language)}`);
    expect(lastLine()?.getAttribute("title")).toBe(COMMIT);
  },
);

// Spec: Sol r1 S1 on F160 (3 Nov): the page stays open across a deploy or a restart, and Help then
// names the server that runs now, not the one the page first asked.
it("names the deploy that runs when Help opens, not the one the page loaded with", async () => {
  serverBuild.readServerBuild.mockResolvedValue({ commit: COMMIT, startedAt: STARTED });
  await render("en");
  await clickHelp();
  await clickHelp();
  serverBuild.readServerBuild.mockResolvedValue({
    commit: "5c0ffee5c0ffee5c0ffee5c0ffee5c0ffee5c0ff",
    startedAt: "2026-11-03T17:30:00.000Z",
  });
  await clickHelp();
  expect(lastLine()?.textContent).toBe(`DMW 5c0ffee · ${formatDateTime("2026-11-03T17:30:00.000Z", "en")}`);
});

it("shows no build line where the server names no deploy", async () => {
  serverBuild.readServerBuild.mockResolvedValue({ commit: null, startedAt: STARTED });
  await render("en");
  await clickHelp();
  expect(document.querySelector('[role="menu"]')).not.toBeNull();
  expect(serverBuild.readServerBuild).toHaveBeenCalled();
  expect(lastLine()).toBeNull();
});
