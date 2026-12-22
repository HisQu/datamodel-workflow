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
    connectorId: "fictional-pc",
    userId: "fictional-owner",
    state: "active",
    name: "Fictional laptop",
    givenName: null,
    toolApproval: "automatic",
    switchedOffTools: [],
    device: {
      label: "fictional-device",
      platformOs: "linux",
      platformArch: "x64",
      connectorVersion: "0.1.0",
      keyFingerprint: "00:11",
    },
    pairedAt: "2026-10-21T08:00:00.000Z",
    revokedAt: null,
    hostedByServer: false,
    status: {
      online: false,
      lastSeenAt: "2026-10-31T08:00:00.000Z",
      reportReceivedAt: null,
      runningVersion: null,
      agents: [],
      apiRoutes: [],
      permissionProfiles: [],
      factSources: {},
      gta: null,
      approvalPageUrl: null,
      agentsAtOnce: null,
    },
  };
  const i18n = createInstance();
  await i18n.init({
    lng: language,
    resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } },
    interpolation: { escapeValue: false },
  });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(
          I18nextProvider,
          { i18n },
          createElement(MemoryRouter, {}, createElement(ConnectorPcLine, { connector, onChanged: () => undefined })),
        ),
      );
      await Promise.resolve();
    });
    const setup = [...container.querySelectorAll("a")].find((link) => link.textContent === label);
    expect(setup?.getAttribute("href")).toBe("/get-started");
    expect(container.querySelector("time")?.dateTime).toBe(connector.status.lastSeenAt);
    expect(container.textContent).not.toContain("systemctl");
    expect(container.textContent).not.toContain("dmw-connector status");
    const fold = [...container.querySelectorAll("button")].find((button) => button.textContent === details);
    expect(fold).toBeDefined();
    await act(async () => {
      fold?.click();
      await Promise.resolve();
    });
    expect(container.textContent).toContain("systemctl --user start dmw-connector");
    expect(container.textContent).toContain("dmw-connector status");
    await act(async () => {
      fold?.click();
      await Promise.resolve();
    });
    expect(container.textContent).not.toContain("systemctl");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
  }
});

// Spec: F153 (decisions-frontend.md, decided 3 Nov 10:58): while the connector isn't running
// there is no tray icon, so the line points to the Start menu entry, and offers the installer
// for a PC where it isn't installed.
it.each([
  ["en", "Start menu", "taskbar", "Get DMW Connector"],
  ["de", "Startmenü", "Taskleiste", "DMW Connector herunterladen"],
])(
  "points an offline Windows PC to the Start menu and offers the installer in %s",
  async (language, startMenu, trayIcon, installer) => {
    const connector: ListedConnector = {
      connectorId: "fictional-pc",
      userId: "fictional-owner",
      state: "active",
      name: "Fictional laptop",
      givenName: null,
      toolApproval: "automatic",
      switchedOffTools: [],
      device: {
        label: "fictional-device",
        platformOs: "win32",
        platformArch: "x64",
        connectorVersion: "0.1.6",
        keyFingerprint: "00:11",
      },
      pairedAt: "2026-10-21T08:00:00.000Z",
      revokedAt: null,
      hostedByServer: false,
      status: {
        online: false,
        lastSeenAt: "2026-11-03T08:00:00.000Z",
        reportReceivedAt: null,
        runningVersion: null,
        agents: [],
        apiRoutes: [],
        permissionProfiles: [],
        factSources: {},
        gta: null,
        approvalPageUrl: null,
        agentsAtOnce: null,
      },
    };
    const i18n = createInstance();
    await i18n.init({
      lng: language,
      resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } },
      interpolation: { escapeValue: false },
    });
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    const container = document.createElement("div");
    const root = createRoot(container);
    try {
      await act(async () => {
        root.render(
          createElement(
            I18nextProvider,
            { i18n },
            createElement(MemoryRouter, {}, createElement(ConnectorPcLine, { connector, onChanged: () => undefined })),
          ),
        );
        await Promise.resolve();
      });
      expect(container.textContent).toContain(startMenu);
      expect(container.textContent).not.toContain(trayIcon);
      const setup = [...container.querySelectorAll("a")].find((link) => link.textContent === installer);
      expect(setup?.getAttribute("href")).toBe("/get-started");
    } finally {
      await act(async () => {
        root.unmount();
        await Promise.resolve();
      });
      vi.unstubAllGlobals();
    }
  },
);

// Spec: a PC's details show the connector version it last reported, the one that runs there, not
// the one it was paired with (14 Dec: a PC paired with 0.1.12 that runs 0.1.15 showed 0.1.12).
it.each([
  ["en", "DMW Connector version", "Details"],
  ["de", "Version des DMW Connectors", "Details"],
])("shows the version a PC paired with an older one now runs in %s", async (language, term, details) => {
  const connector: ListedConnector = {
    connectorId: "fictional-pc",
    userId: "fictional-owner",
    state: "active",
    name: "Fictional laptop",
    givenName: null,
    toolApproval: "automatic",
    switchedOffTools: [],
    device: {
      label: "fictional-device",
      platformOs: "win32",
      platformArch: "x64",
      connectorVersion: "0.1.12",
      keyFingerprint: "00:11",
    },
    pairedAt: "2026-11-30T08:00:00.000Z",
    revokedAt: null,
    hostedByServer: false,
    status: {
      online: true,
      lastSeenAt: "2026-12-14T08:00:00.000Z",
      reportReceivedAt: "2026-12-14T08:00:00.000Z",
      runningVersion: "0.1.15",
      agents: [],
      apiRoutes: [],
      permissionProfiles: [],
      factSources: {},
      gta: null,
      approvalPageUrl: null,
      agentsAtOnce: null,
    },
  };
  const i18n = createInstance();
  await i18n.init({
    lng: language,
    resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } },
    interpolation: { escapeValue: false },
  });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(
          I18nextProvider,
          { i18n },
          createElement(MemoryRouter, {}, createElement(ConnectorPcLine, { connector, onChanged: () => undefined })),
        ),
      );
      await Promise.resolve();
    });
    const fold = [...container.querySelectorAll("button")].find((button) => button.textContent === details);
    await act(async () => {
      fold?.click();
      await Promise.resolve();
    });
    const row = [...container.querySelectorAll("dt")].find((name) => name.textContent === term);
    expect(row?.nextElementSibling?.textContent).toBe("0.1.15");
    expect(container.textContent).not.toContain("0.1.12");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
  }
});

// Spec: PRV-178: a server host follows the key-use grant, and the server pairs it again after a
// revoke, so its line offers no Revoke; a PC's line still does.
it.each([
  ["en", "Revoke", "Details"],
  ["de", "Widerrufen", "Details"],
])("offers Revoke for a PC and not for a server host in %s", async (language, revoke, details) => {
  const pc: ListedConnector = {
    connectorId: "fictional-pc",
    userId: "fictional-owner",
    state: "active",
    name: "Fictional laptop",
    givenName: null,
    toolApproval: "automatic",
    switchedOffTools: [],
    device: {
      label: "fictional-device",
      platformOs: "linux",
      platformArch: "x64",
      connectorVersion: "0.1.15",
      keyFingerprint: "00:11",
    },
    pairedAt: "2026-12-20T08:00:00.000Z",
    revokedAt: null,
    hostedByServer: false,
    status: {
      online: true,
      lastSeenAt: "2026-12-21T08:00:00.000Z",
      reportReceivedAt: null,
      runningVersion: null,
      agents: [],
      apiRoutes: [],
      permissionProfiles: [],
      factSources: {},
      gta: null,
      approvalPageUrl: null,
      agentsAtOnce: null,
    },
  };
  const host: ListedConnector = {
    ...pc,
    connectorId: "fictional-server-host",
    name: "DMW server",
    device: { ...pc.device, label: "DMW server", platformOs: "dmw-server", platformArch: "none" },
    hostedByServer: true,
  };
  const i18n = createInstance();
  await i18n.init({
    lng: language,
    resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } },
    interpolation: { escapeValue: false },
  });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const offered: boolean[] = [];
  for (const connector of [pc, host]) {
    const container = document.createElement("div");
    const root = createRoot(container);
    try {
      await act(async () => {
        root.render(
          createElement(
            I18nextProvider,
            { i18n },
            createElement(MemoryRouter, {}, createElement(ConnectorPcLine, { connector, onChanged: () => undefined })),
          ),
        );
        await Promise.resolve();
      });
      const fold = [...container.querySelectorAll("button")].find((button) => button.textContent === details);
      expect(fold).toBeDefined();
      await act(async () => {
        fold?.click();
        await Promise.resolve();
      });
      offered.push([...container.querySelectorAll("button")].some((button) => button.textContent === revoke));
    } finally {
      await act(async () => {
        root.unmount();
        await Promise.resolve();
      });
    }
  }
  vi.unstubAllGlobals();
  expect(offered).toEqual([true, false]);
});
