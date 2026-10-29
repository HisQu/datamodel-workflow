// @vitest-environment happy-dom
// Spec: F119 (Johannes, 29 Oct: "Verbindungen" "seems kinda useless", condensed and last),
// IM-ACCOUNT, P-B and P-C: one line per service with its status and its action; a service the
// server hasn't set up says why and offers no action; the explanation is in help, not on the page.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ProviderStatus } from "../../../api/externalConnectionsApi";
import i18n from "../../../i18n";
import ExternalConnections from "./ExternalConnections";

const statuses: ProviderStatus[] = [];

vi.mock("../../../api/externalConnectionsApi", () => ({
  listExternalConnections: () => Promise.resolve(statuses),
  disconnect: () => Promise.resolve("revoked"),
}));
vi.mock("../preferences/userPreferences", () => ({
  useUserPreferences: () => ({ preferences: { openHelpInNewTab: false } }),
}));

const provider = (name: string, rest: Partial<ProviderStatus>): ProviderStatus =>
  ({ provider: name.toLowerCase(), displayName: name, off: null, connection: null, installationUrl: null, ...rest });

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  statuses.splice(0, statuses.length,
    provider("GitHub", { off: "not_configured" }),
    provider("Gitea", {}),
    provider("GitLab", { connection: { id: "c1", accountLogin: "example-historian", state: "active", connectedAt: "2026-10-29T00:00:00Z" } }));
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  const router = createMemoryRouter([{ path: "*", element: createElement(ExternalConnections) }], { initialEntries: ["/profile"] });
  await act(async () => {
    root.render(createElement(RouterProvider, { router }));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
});

const rows = () => [...container.querySelectorAll("li")];
const buttons = (row: Element | undefined) => [...(row?.querySelectorAll("button") ?? [])].map((button) => button.textContent);

describe("the Account page's connections (F119)", () => {
  it("gives each service one line with its status and its action", () => {
    expect(rows()).toHaveLength(3);
    expect(rows()[1]?.textContent).toContain(i18n.t("profile.connections.notConnected"));
    expect(buttons(rows()[1])).toEqual([i18n.t("profile.connections.connect", { provider: "Gitea" })]);
    expect(rows()[2]?.textContent).toContain("example-historian");
    expect(buttons(rows()[2])).toEqual([i18n.t("profile.connections.disconnect")]);
  });

  it("says why a service the server hasn't set up has no action, and who can set it up", () => {
    expect(rows()[0]?.textContent).toContain(i18n.t("profile.connections.off.not_configured"));
    expect(buttons(rows()[0])).toEqual([]);
  });

  it("leaves the explanation to help: no paragraph, only the link", () => {
    expect(container.querySelectorAll("section > p")).toHaveLength(0);
    expect(container.textContent).toContain(i18n.t("help.articles.githubConnection.question"));
  });
});
