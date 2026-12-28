// @vitest-environment happy-dom
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { pressInEditor } from "../../../ui/content/source/monaco/editorInput.test.fixture";
import HelpTopBar from "./HelpTopBar";

const session = vi.hoisted(() => ({ status: "signedIn" }));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session }) }));
vi.mock("../../../shell/AccountMenu", () => ({ default: () => null }));
vi.mock("../../../ui/controls/LanguageThemeControls", () => ({ default: () => null }));

let container: HTMLDivElement;
let root: Root;
const probe = { address: "" };

function HelpPage() {
  const location = useLocation();
  useEffect(() => {
    probe.address = location.pathname;
  });
  return createElement(HelpTopBar);
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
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
});

const click = async (element: Element | null) => {
  if (!(element instanceof HTMLElement)) throw new Error("Missing the control");
  await act(async () => {
    element.click();
    await Promise.resolve();
  });
};

// Spec: web-app.md WA-6: "?" in the help goes back to the page help was opened from, wherever one went in the help.
describe("the help's top bar", () => {
  it("keeps the page help was opened from when going to the help's start", async () => {
    const router = createMemoryRouter(
      [
        { path: "/help/:page", element: createElement(HelpPage) },
        { path: "*", element: null },
      ],
      { initialEntries: [{ pathname: "/help/threads", state: { helpReturnTo: "/threads/t-1" } }] },
    );
    await act(async () => {
      root.render(createElement(RouterProvider, { router }));
      await Promise.resolve();
    });
    await click(container.querySelector("header a[href='/help/start']"));
    expect(probe.address).toBe("/help/start");
    await click(container.querySelector("button[aria-pressed=true]"));
    expect(router.state.location.pathname).toBe("/threads/t-1");
  });

  // Spec: web-app.md WA-6: the help is open without signing in; whoever reads it signed out signs in from there.
  it.each([
    ["signedOut", ["/login"]],
    ["signedIn", []],
    ["checking", []],
  ])("leads to the sign-in page only while signed out (%s)", async (status, links) => {
    session.status = status;
    const router = createMemoryRouter([{ path: "/help/:page", element: createElement(HelpPage) }], {
      initialEntries: ["/help/threads"],
    });
    await act(async () => {
      root.render(createElement(RouterProvider, { router }));
      await Promise.resolve();
    });
    session.status = "signedIn";
    expect(container.querySelector("header")).not.toBeNull();
    const signIn = [...container.querySelectorAll("a")].filter((link) => link.textContent === i18n.t("app.toLogin"));
    expect(signIn.map((link) => link.getAttribute("href"))).toEqual(links);
  });

  // Spec: HelpSearch: "/" jumps to the search, but is a character where the person types (#356).
  it("jumps to the search by its key, but not for one typed into the source editor", async () => {
    const router = createMemoryRouter([{ path: "/help/:page", element: createElement(HelpPage) }], {
      initialEntries: ["/help/threads"],
    });
    await act(async () => {
      root.render(createElement(RouterProvider, { router }));
      await Promise.resolve();
    });
    const search = container.querySelector('input[type="search"]');
    act(() => {
      pressInEditor("/");
    });
    expect(document.activeElement).not.toBe(search);
    act(() => {
      document.body.dispatchEvent(new KeyboardEvent("keydown", { key: "/", bubbles: true }));
    });
    expect(document.activeElement).toBe(search);
  });
});
