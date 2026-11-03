// @vitest-environment happy-dom
import { createInstance } from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import { ENGLISH, GERMAN } from "../../../i18n/localeResources";
import ConnectorPcLine from "./ConnectorPcLine";

// Spec: PK2-T-fixes-brief T3: an offline Linux PC leads with existing setup,
// keeps last-seen, and leaves both shell commands under Details.
it.each([
  ["en", "Get DMW Connector", "Details"],
  ["de", "DMW Connector herunterladen", "Details"],
])("offers setup before shell recovery for an offline Linux PC in %s", async (language, label, details) => {
  const connector: ListedConnector = {
    connectorId: "fictional-pc", userId: "fictional-owner", state: "active",
    name: "Fictional laptop", givenName: null, toolApproval: "automatic",
    device: { label: "fictional-device", platformOs: "linux", platformArch: "x64", connectorVersion: "0.1.0", keyFingerprint: "00:11" },
    pairedAt: "2026-10-21T08:00:00.000Z", revokedAt: null, hostedByServer: false,
    status: { online: false, lastSeenAt: "2026-10-31T08:00:00.000Z", reportReceivedAt: null, agents: [], apiRoutes: [], permissionProfiles: [], factSources: {}, gta: null, approvalPageUrl: null, agentsAtOnce: null },
  };
  const i18n = createInstance();
  await i18n.init({ lng: language, resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } }, interpolation: { escapeValue: false } });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(I18nextProvider, { i18n }, createElement(MemoryRouter, {}, createElement(ConnectorPcLine, { connector, onChanged: () => undefined }))));
      await Promise.resolve();
    });
    const setup = [...container.querySelectorAll("a")].find((link) => link.textContent === label);
    expect(setup?.getAttribute("href")).toBe("/get-started");
    expect(container.querySelector("time")?.dateTime).toBe(connector.status.lastSeenAt);
    expect(container.textContent).not.toContain("systemctl");
    expect(container.textContent).not.toContain("dmw-connector status");
    const fold = [...container.querySelectorAll("button")].find((button) => button.textContent === details);
    expect(fold).toBeDefined();
    await act(async () => { fold?.click(); await Promise.resolve(); });
    expect(container.textContent).toContain("systemctl --user start dmw-connector");
    expect(container.textContent).toContain("dmw-connector status");
    await act(async () => { fold?.click(); await Promise.resolve(); });
    expect(container.textContent).not.toContain("systemctl");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});
