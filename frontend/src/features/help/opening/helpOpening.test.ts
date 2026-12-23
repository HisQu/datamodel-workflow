// @vitest-environment happy-dom
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HELP_GLOSSARY } from "../helpArticles";
import { HELP_WINDOW_NAME, useHelpClose, useHelpOpener } from "./helpOpening";

const preferences = vi.hoisted(() => ({ openHelpInNewTab: true }));
vi.mock("../../profile/preferences/userPreferences", () => ({
  useUserPreferences: () => ({
    preferences: { workflowGraphDensity: "standard", openHelpInNewTab: preferences.openHelpInNewTab },
  }),
}));

let container: HTMLDivElement;
let root: Root;
const probe: { opener: ReturnType<typeof useHelpOpener> | null; close: () => void; address: string } = {
  opener: null,
  close: () => undefined,
  address: "",
};

function Probe() {
  const opener = useHelpOpener();
  const close = useHelpClose();
  const location = useLocation();
  useEffect(() => {
    probe.opener = opener;
    probe.close = close;
    probe.address = `${location.pathname}${location.hash}`;
  });
  return null;
}

function opener(): ReturnType<typeof useHelpOpener> {
  if (probe.opener === null) throw new Error("The probe has not rendered");
  return probe.opener;
}

async function renderAt(path: string) {
  const router = createMemoryRouter([{ path: "*", element: createElement(Probe) }], { initialEntries: [path] });
  await act(async () => {
    root.render(createElement(RouterProvider, { router }));
    await Promise.resolve();
  });
}

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  preferences.openHelpInNewTab = true;
  window.name = "";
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
  vi.restoreAllMocks();
});

// Spec: web-app.md WA-6: Personal preferences say whether help opens in its own tab; "?" in the help goes back.
describe("opening and closing help", () => {
  it("opens help in one named tab by default, so a second '?' reuses it", async () => {
    const open = vi.spyOn(window, "open").mockReturnValue(null);
    await renderAt("/threads");
    opener().open(HELP_GLOSSARY);
    expect(open).toHaveBeenCalledWith("/help/glossary", HELP_WINDOW_NAME);
    expect(opener().linkProps(HELP_GLOSSARY)).toEqual({ href: "/help/glossary", target: HELP_WINDOW_NAME });
    expect(probe.address).toBe("/threads");
  });

  it("opens help in place when the setting is off, and closing it returns to the page it came from", async () => {
    preferences.openHelpInNewTab = false;
    await renderAt("/threads/t-1#entry-8");
    await act(async () => {
      opener().open({ page: "threads", section: "fork" });
      await Promise.resolve();
    });
    expect(probe.address).toBe("/help/threads#fork");
    // Moving within the help keeps where it was opened from.
    await act(async () => {
      opener().open(HELP_GLOSSARY);
      await Promise.resolve();
    });
    await act(async () => {
      probe.close();
      await Promise.resolve();
    });
    expect(probe.address).toBe("/threads/t-1#entry-8");
  });

  it("closes the help tab the app opened, and returns to the app's tab", async () => {
    const appTab = { closed: false, focus: vi.fn(), location: { origin: window.location.origin } };
    vi.spyOn(window, "opener", "get").mockReturnValue(appTab);
    const closeTab = vi.spyOn(window, "close").mockImplementation(() => {
      vi.spyOn(window, "closed", "get").mockReturnValue(true);
    });
    window.name = HELP_WINDOW_NAME;
    await renderAt("/help/glossary");
    probe.close();
    expect(appTab.focus).toHaveBeenCalled();
    expect(closeTab).toHaveBeenCalled();
  });

  it("goes to the app's start from help opened by its address, with no page to return to", async () => {
    await renderAt("/help/glossary");
    await act(async () => {
      probe.close();
      await Promise.resolve();
    });
    expect(probe.address).toBe("/");
  });
});
