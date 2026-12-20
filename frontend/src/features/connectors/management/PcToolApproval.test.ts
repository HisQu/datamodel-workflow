// @vitest-environment happy-dom
import { createInstance } from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { I18nextProvider } from "react-i18next";
import { expect, it, vi } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import { ENGLISH } from "../../../i18n/localeResources";
import PcToolApproval from "./PcToolApproval";

const api = vi.hoisted(() => ({ setToolApproval: vi.fn() }));
vi.mock("../../../api/connectorsApi", () => api);

// Spec: Johannes, 3 Nov 18:47: a PC's tool approval is an in-app setting, as in T3 Code; its
// owner sees the current choice and changes it on the PC's line (PRV-092).
it("shows a PC's tool approval and sends the other choice to the server", async () => {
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
      connectorVersion: "0.1.7",
      keyFingerprint: "00:11",
    },
    pairedAt: "2026-10-21T08:00:00.000Z",
    revokedAt: null,
    hostedByServer: false,
    status: {
      online: true,
      lastSeenAt: null,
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
  api.setToolApproval.mockResolvedValue({ ...connector, toolApproval: "ask_in_app" });
  const changed = vi.fn();
  const i18n = createInstance();
  await i18n.init({ lng: "en", resources: { en: { translation: ENGLISH } }, interpolation: { escapeValue: false } });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(I18nextProvider, { i18n }, createElement(PcToolApproval, { connector, onChanged: changed })),
      );
      await Promise.resolve();
    });
    const button = (text: string) =>
      [...container.querySelectorAll("button")].find((each) => each.textContent === text);
    expect(button("Automatic")?.getAttribute("aria-pressed")).toBe("true");
    expect(button("Ask in the app")?.getAttribute("aria-pressed")).toBe("false");
    await act(async () => {
      button("Automatic")?.click();
      await Promise.resolve();
    });
    expect(api.setToolApproval).not.toHaveBeenCalled();
    await act(async () => {
      button("Ask in the app")?.click();
      await Promise.resolve();
    });
    expect(api.setToolApproval).toHaveBeenCalledExactlyOnceWith("fictional-pc", "ask_in_app");
    expect(changed).toHaveBeenCalledOnce();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
  }
});
