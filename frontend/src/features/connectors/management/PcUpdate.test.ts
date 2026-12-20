// @vitest-environment happy-dom
import { createInstance } from "i18next";
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { ENGLISH, GERMAN } from "../../../i18n/localeResources";
import { FollowPcProvider, useFollowing } from "../pcPage/followPc";
import type { UpdateOffer } from "./connectorUpdate";
import PcUpdate from "./PcUpdate";

const installConnectorUpdate = vi.fn<(connectorId: string) => Promise<"sent" | "no_answer" | "update_needed">>();
vi.mock("../../../api/connectorsApi", () => ({
  installConnectorUpdate: (connectorId: string) => installConnectorUpdate(connectorId),
}));

afterEach(() => {
  installConnectorUpdate.mockReset();
  vi.unstubAllGlobals();
});

/** The Connectors page's follow, as the page gives it (F161). */
function Following({ children }: { children: ReactNode }) {
  const following = useFollowing(() => undefined);
  return createElement(FollowPcProvider, { value: following.value }, children);
}

const WINDOWS_INSTALLER = {
  os: "windows",
  arch: "x86_64",
  kind: "installer",
  file: "dmw-connector-0.1.8.exe",
  size: 2e6,
  sha256: "ab",
  url: "https://dmw.example.invalid/0.1.8/windows",
} as const;
const TRAY_OFFER: UpdateOffer = {
  version: "0.1.8",
  through: "tray",
  install: { kind: "installer", download: WINDOWS_INSTALLER },
};
const LINUX_COMMAND = "curl -fsSL https://dmw.example.invalid/connector/install.sh | sh";
const LINUX_OFFER: UpdateOffer = {
  version: "0.1.8",
  through: "installer",
  install: { kind: "command", command: LINUX_COMMAND },
};

async function rendered(language: string, offer: UpdateOffer) {
  const i18n = createInstance();
  await i18n.init({
    lng: language,
    resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } },
    interpolation: { escapeValue: false },
  });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    const line = createElement(PcUpdate, { connectorId: "fictional-pc", pcName: "Fictional laptop", offer });
    root.render(
      createElement(I18nextProvider, { i18n }, createElement(MemoryRouter, {}, createElement(Following, null, line))),
    );
    await Promise.resolve();
  });
  return {
    container,
    unmount: () =>
      act(async () => {
        root.unmount();
        await Promise.resolve();
      }),
  };
}

async function click(container: HTMLElement, label: string) {
  const button = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  expect(button, label).toBeDefined();
  await act(async () => {
    button?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
}

// Spec: F159: one click on Update asks that PC's tray to install the newer release; the line
// then says it is updating, and the page follows the PC (F161) until it comes back with the new
// version. A connector that can't be asked gets the release's installer.
it.each([
  ["en", "Update to 0.1.8", "Updating…"],
  ["de", "Auf 0.1.8 aktualisieren", "Wird aktualisiert …"],
])("one click asks the PC's tray to install, then says it is updating (%s)", async (language, label, updating) => {
  installConnectorUpdate.mockResolvedValue("sent");
  const { container, unmount } = await rendered(language, TRAY_OFFER);
  try {
    await click(container, label);
    expect(installConnectorUpdate).toHaveBeenCalledWith("fictional-pc");
    // "Updating…" shows only while the page follows its PCs, so the click started the follow.
    expect(container.textContent).toBe(updating);
  } finally {
    await unmount();
  }
});

// Spec: #226, #232: "Get" opens what to run for that release on that PC's own system, never the
// setup, which a paired PC has finished.
it("offers this release's Windows installer when the PC's connector can't be asked to update", async () => {
  installConnectorUpdate.mockResolvedValue("update_needed");
  const { container, unmount } = await rendered("en", TRAY_OFFER);
  try {
    await click(container, "Update to 0.1.8");
    await click(container, "Get 0.1.8");
    const links = [...container.querySelectorAll("a")].map((link) => link.getAttribute("href"));
    expect(links).toEqual([WINDOWS_INSTALLER.url]);
  } finally {
    await unmount();
  }
});

it("offers a Linux PC, which has no tray, the install command to paste there, with no Update to click", async () => {
  const { container, unmount } = await rendered("de", LINUX_OFFER);
  try {
    expect([...container.querySelectorAll("button")].map((button) => button.textContent)).toEqual([
      "0.1.8 herunterladen",
    ]);
    expect(container.querySelector("a")).toBeNull();
    await click(container, "0.1.8 herunterladen");
    expect(container.textContent).toContain(LINUX_COMMAND);
    expect(container.textContent).toContain("Terminal auf Fictional laptop");
  } finally {
    await unmount();
  }
});
