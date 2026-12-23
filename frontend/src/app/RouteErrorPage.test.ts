// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, createPath, RouterProvider, type RouteObject } from "react-router";
import { afterEach, beforeEach, expect, it, vi, type MockInstance } from "vitest";
import { allowing } from "../api/access/decisionFixtures";
import type { BrowserSession } from "../api/accountsApi";
import { UiErrorException } from "../errors/uiError";
import i18n from "../i18n";
import { chosenProject, inProjects } from "../projects/projectContextFixture";
import { SessionContext, type SessionContextValue } from "../session/sessionContext";
import type { SessionState } from "../session/sessionMachine";
import { withWorkspace } from "../shell/workspace/workspaceTestFixture";
import { newTabAddress } from "../shared/routing/appPaths";
import RouteErrorPage from "./RouteErrorPage";
import WorkingAppBoundary from "./WorkingAppBoundary";

/**
 * Spec: A-B10 and NFR-5: a page that throws on every render is said and logged, and leaves a way to a place that works
 * and a way to sign out: in a work tab the tab's start (the top bar keeps Sign out), in the window the working app or
 * sign-in and Sign out, and above the tabs the working app's boundary. Fictional data only.
 */

const SESSION: BrowserSession = {
  account: {
    userId: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a",
    email: "erika@example.org",
    displayName: "Erika Beispiel",
    accountRole: "member",
  },
  csrfToken: "fictional-csrf-token",
  sessionTag: "fictional-session-tag",
  expiresAt: "2026-12-01T10:00:00Z",
  decisions: allowing([]),
  listsEveryProject: false,
};
const SIGNED_IN: SessionState = { status: "signedIn", session: SESSION };

let container: HTMLDivElement;
let root: Root;
let logged: MockInstance<Console["error"]>;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  // React reports the thrown render too; the app's own log line is asserted below.
  logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  logged.mockRestore();
  vi.unstubAllGlobals();
});

function Throws(): ReactNode {
  throw new Error("Fictional render failure");
}

function inSession(children: ReactNode, session: SessionState, signOut = vi.fn(() => Promise.resolve())) {
  const value: SessionContextValue = {
    session,
    signIn: () => Promise.resolve(),
    signOut,
    retrySessionCheck: () => undefined,
    accountRenamed: () => undefined,
  };
  return createElement(SessionContext.Provider, { value }, children);
}

async function show(element: ReactNode): Promise<void> {
  await act(async () => {
    root.render(element);
    await Promise.resolve();
  });
}

function button(label: string): HTMLButtonElement | undefined {
  return [...container.querySelectorAll("button")].find((each) => each.textContent === label);
}

async function press(label: string): Promise<void> {
  await act(async () => {
    const found = button(label);
    if (found === undefined) throw new Error(`no button ${label}`);
    found.click();
    await Promise.resolve();
    await Promise.resolve();
  });
}

/** The window's pages as `appRoutes` arranges them: one boundary over pages that throw, the rest the working app. */
function windowAt(address: string) {
  const pages: RouteObject[] = [
    { path: "/help", element: createElement(Throws) },
    { path: "/login", element: createElement(Throws) },
    { path: "*", element: "the working app" },
  ];
  return createMemoryRouter([{ errorElement: createElement(RouteErrorPage, { place: "window" }), children: pages }], {
    initialEntries: [address],
  });
}

it("says and logs the error, and takes a signed-in person from a window page to the working app", async () => {
  const router = windowAt("/help");
  await show(inSession(createElement(RouterProvider, { router }), SIGNED_IN));
  expect(container.textContent).toContain(i18n.t("errors.unexpected.title"));
  expect(logged).toHaveBeenCalledWith("Unexpected error in the web app.", expect.any(Error));
  expect(button("Try again")).toBeDefined();
  await press("Go to Documents");
  expect(router.state.location.pathname).toBe("/documents");
  expect(container.textContent).toBe("the working app");
});

it("signs out from a window page, and stays with the failure said when signing out fails", async () => {
  const router = windowAt("/help");
  const failing = vi.fn(() => Promise.reject(new UiErrorException({ kind: "serverUnreachable" })));
  await show(inSession(createElement(RouterProvider, { router }), SIGNED_IN, failing));
  await press("Sign out");
  expect(failing).toHaveBeenCalledOnce();
  expect(router.state.location.pathname).toBe("/help");
  expect(container.textContent).toContain("The server does not answer");

  const signingOut = vi.fn(() => Promise.resolve());
  await show(inSession(createElement(RouterProvider, { router }), SIGNED_IN, signingOut));
  await press("Sign out");
  expect(router.state.location.pathname).toBe("/login");
});

it("offers sign-in to someone signed out, except on the sign-in page itself", async () => {
  const help = windowAt("/help");
  await show(inSession(createElement(RouterProvider, { router: help }), { status: "signedOut" }));
  expect(button("Sign out")).toBeUndefined();
  await press("Sign in");
  expect(help.state.location.pathname).toBe("/login");
  expect(container.textContent).toContain(i18n.t("errors.unexpected.title"));
  expect(button("Sign in")).toBeUndefined();
});

/** A work tab's pages under the tab's router and its workspace, in a fictional project. */
async function showTab(address: string) {
  const page = createMemoryRouter(
    [
      {
        errorElement: createElement(RouteErrorPage, { place: "tab" }),
        children: [
          { path: "/documents", element: createElement(Throws) },
          { path: "/new-tab", element: createElement(Throws) },
        ],
      },
    ],
    { initialEntries: [address] },
  );
  const tab = withWorkspace(createElement(RouterProvider, { router: page }), page);
  await show(inSession(inProjects(tab, chosenProject("fictional-project", allowing([]))), SIGNED_IN));
  return page;
}

it("takes a work tab to its New tab page in the tab's project, and leaves Sign out to the top bar", async () => {
  const page = await showTab("/documents");
  expect(container.textContent).toContain(i18n.t("errors.unexpected.title"));
  expect(button("Sign out")).toBeUndefined();
  await press("Go to New tab");
  expect(createPath(page.state.location)).toBe(newTabAddress("fictional-project"));
});

it("offers no way to New tab when the New tab page is what failed", async () => {
  await showTab("/new-tab");
  expect(container.textContent).toContain(i18n.t("errors.unexpected.title"));
  expect(button("Go to New tab")).toBeUndefined();
});

it("says and logs an error above the tabs' routers, with Try again and Sign out, never a blank window", async () => {
  const signOut = vi.fn(() => Promise.resolve());
  await show(inSession(createElement(WorkingAppBoundary, null, createElement(Throws)), SIGNED_IN, signOut));
  expect(container.textContent).toContain(i18n.t("errors.unexpected.title"));
  expect(logged).toHaveBeenCalledWith("Unexpected error in the web app.", expect.any(Error));
  expect(button("Try again")).toBeDefined();
  await press("Sign out");
  expect(signOut).toHaveBeenCalledOnce();
});
