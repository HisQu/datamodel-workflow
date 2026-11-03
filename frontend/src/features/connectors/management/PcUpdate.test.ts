// @vitest-environment happy-dom
import { createInstance } from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { ENGLISH, GERMAN } from "../../../i18n/localeResources";
import PcUpdate from "./PcUpdate";

const installConnectorUpdate = vi.fn<(connectorId: string) => Promise<"sent" | "no_answer" | "update_needed">>();
vi.mock("../../../api/connectorsApi", () => ({ installConnectorUpdate: (connectorId: string) => installConnectorUpdate(connectorId) }));

afterEach(() => {
  installConnectorUpdate.mockReset();
  vi.unstubAllGlobals();
});

async function rendered(language: string, through: "tray" | "installer") {
  const i18n = createInstance();
  await i18n.init({ lng: language, resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } }, interpolation: { escapeValue: false } });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(createElement(I18nextProvider, { i18n }, createElement(MemoryRouter, {}, createElement(PcUpdate, { connectorId: "fictional-pc", offer: { version: "0.1.8", through }, onRefresh: () => undefined }))));
    await Promise.resolve();
  });
  return { container, unmount: () => act(async () => { root.unmount(); await Promise.resolve(); }) };
}

async function click(container: HTMLElement, label: string) {
  const button = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  expect(button, label).toBeDefined();
  await act(async () => { button?.click(); await Promise.resolve(); await Promise.resolve(); });
}

// Spec: F159: one click on Update asks that PC's tray to install the newer release; the line
// then says it is updating. A connector that can't be asked gets the release's installer.
it.each([
  ["en", "Update to 0.1.8", "Updating…"],
  ["de", "Auf 0.1.8 aktualisieren", "Wird aktualisiert …"],
])("one click asks the PC's tray to install, then says it is updating (%s)", async (language, label, updating) => {
  installConnectorUpdate.mockResolvedValue("sent");
  const { container, unmount } = await rendered(language, "tray");
  try {
    await click(container, label);
    expect(installConnectorUpdate).toHaveBeenCalledWith("fictional-pc");
    expect(container.textContent).toBe(updating);
  } finally {
    await unmount();
  }
});

it("offers the installer when the PC's connector can't be asked to update", async () => {
  installConnectorUpdate.mockResolvedValue("update_needed");
  const { container, unmount } = await rendered("en", "tray");
  try {
    await click(container, "Update to 0.1.8");
    const link = [...container.querySelectorAll("a")].find((candidate) => candidate.textContent === "Get 0.1.8");
    expect(link?.getAttribute("href")).toBe("/get-started");
  } finally {
    await unmount();
  }
});

it("offers a PC without a tray the installer at once, with no Update to click", async () => {
  const { container, unmount } = await rendered("de", "installer");
  try {
    expect(container.querySelector("button")).toBeNull();
    const link = [...container.querySelectorAll("a")].find((candidate) => candidate.textContent === "0.1.8 herunterladen");
    expect(link?.getAttribute("href")).toBe("/get-started");
  } finally {
    await unmount();
  }
});
