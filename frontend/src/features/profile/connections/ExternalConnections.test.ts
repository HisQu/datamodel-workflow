// @vitest-environment happy-dom
// Spec: F119 (Johannes, 29 Oct: "Verbindungen" "seems kinda useless", condensed and last),
// IM-ACCOUNT, P-B and P-C: one line per service with its status and its action; a service the
// server hasn't set up says why and offers no action; what a connection is lives in help, and
// what an action does shows on hover or focus. Johannes, 19 Nov, on a link to install DMW's App
// beside "Disconnect": "this is not clear to the user!": the line holds only the connection's
// state and its action.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ExternalConnection, ProviderStatus } from "../../../api/externalConnectionsApi";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import ExternalConnections from "./ExternalConnections";

const api = vi.hoisted(() => ({
  statuses: [] as ProviderStatus[],
  list: vi.fn(() => Promise.resolve(api.statuses)),
  disconnect: vi.fn((_id: string): Promise<string> => Promise.resolve("revoked")),
}));

vi.mock("../../../api/externalConnectionsApi", () => ({
  listExternalConnections: api.list,
  disconnect: api.disconnect,
}));
const viewer = vi.hoisted(() => ({ accountRole: "member" }));
vi.mock("../../../session/sessionContext", () => ({
  useSession: () => ({ session: { status: "signedIn", session: { account: { accountRole: viewer.accountRole } } } }),
}));
vi.mock("../preferences/userPreferences", () => ({
  useUserPreferences: () => ({ preferences: { openHelpInNewTab: false } }),
}));

const connection = (id: string, state: ExternalConnection["state"]): ExternalConnection => ({
  id,
  accountLogin: "example-historian",
  state,
  connectedAt: "2026-10-29T00:00:00Z",
});
const provider = (name: string, rest: Partial<ProviderStatus>): ProviderStatus => ({
  provider: name.toLowerCase(),
  displayName: name,
  off: null,
  connection: null,
  installationUrl: null,
  ...rest,
});

let container: HTMLDivElement;
let root: Root;
const settle = () =>
  act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  viewer.accountRole = "member";
  api.disconnect.mockClear();
  api.list.mockClear();
  api.statuses.splice(
    0,
    api.statuses.length,
    provider("GitHub", { off: "not_configured" }),
    provider("Gitea", {}),
    provider("GitLab", {
      connection: connection("c-active", "active"),
      installationUrl: "https://example.org/install",
    }),
    provider("Forgejo", { connection: connection("c-broken", "needs_reconnect") }),
  );
  await render();
});
const render = async () => {
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  const router = createMemoryRouter([{ path: "*", element: createElement(ExternalConnections) }], {
    initialEntries: ["/profile"],
  });
  await act(async () => {
    root.render(createElement(RouterProvider, { router }));
    await Promise.resolve();
  });
  await settle();
};
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});

const row = (name: string) => [...container.querySelectorAll("li")].find((entry) => entry.textContent.startsWith(name));
const buttons = (name: string) => [...(row(name)?.querySelectorAll("button") ?? [])];
const labels = (name: string) => buttons(name).map((button) => button.textContent);
/** What the page shows, without what only screen readers hear. */
const visibleText = () => {
  const copy = container.cloneNode(true) as HTMLElement;
  copy.querySelectorAll(".sr-only").forEach((hidden) => {
    hidden.remove();
  });
  return copy.textContent;
};

describe("the Account page's connections (F119)", () => {
  it("gives each service one line with its status and its action", () => {
    expect(row("Gitea")?.textContent).toContain(i18n.t("profile.connections.notConnected"));
    expect(labels("Gitea")).toEqual([i18n.t("profile.connections.connect", { provider: "Gitea" })]);
    expect(row("GitLab")?.textContent).toContain("example-historian");
    expect(labels("GitLab")).toEqual([i18n.t("profile.connections.disconnect")]);
    // Which repositories DMW's App may read is chosen on the provider, at import: no link here.
    expect(row("GitLab")?.querySelectorAll("a")).toHaveLength(0);
    // A connection the provider stopped accepting can be renewed, or removed for good.
    expect(row("Forgejo")?.textContent).toContain(
      i18n.t("profile.connections.needsReconnect", { provider: "Forgejo" }),
    );
    expect(labels("Forgejo")).toEqual([
      i18n.t("profile.connections.connectAgain", { provider: "Forgejo" }),
      i18n.t("profile.connections.disconnect"),
    ]);
  });

  it("says why a service the server hasn't set up has no action, and who can set it up", () => {
    expect(row("GitHub")?.textContent).toContain(i18n.t("profile.connections.off.not_configured"));
    expect(labels("GitHub")).toEqual([]);
  });

  it("tells an administrator where the server sets the service up, instead of asking themselves", async () => {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    container.remove();
    viewer.accountRole = "administrator";
    await render();
    expect(row("GitHub")?.textContent).toContain(i18n.t("profile.connections.offAdministrator.not_configured"));
    expect(row("GitHub")?.textContent).not.toContain(i18n.t("profile.connections.off.not_configured"));
  });

  it("leaves what a connection is to help, and shows what an action does on focus", async () => {
    const help = [...container.querySelectorAll("a")].find(
      (link) => link.textContent === i18n.t("help.articles.githubConnection.question"),
    );
    expect(help?.getAttribute("href")).toBe(appPaths.help("github", null));
    const disconnectHint = i18n.t("profile.connections.disconnectHint");
    expect(visibleText()).not.toContain(disconnectHint);

    const disconnectButton = buttons("GitLab")[0];
    expect(document.getElementById(disconnectButton?.getAttribute("aria-describedby") ?? "")?.textContent).toBe(
      disconnectHint,
    );
    await act(async () => {
      disconnectButton?.focus();
      await Promise.resolve();
    });
    expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe(disconnectHint);
  });

  it("disconnects and says that the provider withdrew access too", async () => {
    await act(async () => {
      buttons("GitLab")[0]?.click();
      await Promise.resolve();
    });
    await settle();
    expect(api.disconnect).toHaveBeenCalledWith("c-active");
    expect(container.textContent).toContain(i18n.t("profile.connections.disconnected.revoked", { provider: "GitLab" }));
  });

  it("keeps the warning to withdraw access by hand when the list then fails to load", async () => {
    api.disconnect.mockResolvedValueOnce("failed");
    api.list.mockRejectedValueOnce(new Error("offline"));
    await act(async () => {
      buttons("GitLab")[0]?.click();
      await Promise.resolve();
    });
    await settle();
    expect(container.querySelectorAll("li")).toHaveLength(0);
    expect(container.textContent).toContain(i18n.t("profile.connections.disconnected.failed", { provider: "GitLab" }));
  });
});
