import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, type InitialEntry, type RouteObject } from "react-router";
import { afterEach, beforeEach, vi } from "vitest";
import i18n from "../../i18n";
import SessionProvider from "../../session/SessionProvider";
import ThemeProvider from "../../theme/ThemeProvider";

/**
 * An auth page on the real session provider with only the browser's fetch stubbed (#339): no session is found, a
 * sign-in waits until the test answers it, and the sign-in page's two reads answer as a closed deployment. A test file
 * calls `withAuthFetch()` once and `mountAuthPage` in its own `beforeEach`.
 */
export const ACCOUNT = {
  id: "fictional-user",
  email: "ida@example.org",
  display_name: "Ida Fiktiv",
  account_role: "member",
};
export const STARTED = {
  session: {
    user: ACCOUNT,
    csrf_token: "fictional-csrf",
    session_tag: "fictional-tag",
    expires_at: "2026-12-31T10:00:00Z",
    decisions: [],
    lists_every_project: false,
  },
};
export const problem = (code: string, status: number) =>
  new Response(
    JSON.stringify({
      type: `urn:dmw:error:${code}`,
      title: code,
      status,
      detail: "",
      instance: "/",
      code,
      request_id: "r",
      details: {},
    }),
    { status, headers: { "Content-Type": "application/problem+json" } },
  );
export const json = (body: object, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

/** The sign-ins sent, each answered when the test chooses. */
export const signIns: ((answer: Response) => void)[] = [];
const fetchStub = vi.fn<typeof fetch>((input, init) => {
  const address = input instanceof Request ? input.url : input instanceof URL ? input.href : input;
  const path = new URL(address, "http://localhost").pathname;
  if (path === "/api/accounts/sessions" && init?.method === "POST")
    return new Promise<Response>((resolve) => signIns.push(resolve));
  if (path === "/api/accounts/sessions/current") return Promise.resolve(problem("authentication_required", 401));
  if (path === "/api/accounts/first-administrator") return Promise.resolve(json({ setup_open: false }));
  if (path === "/api/accounts/registration")
    return Promise.resolve(json({ self_registration: "off", email_delivery: false }));
  return Promise.resolve(problem("resource_not_found", 404));
});

/** Lets every answer given so far take effect: the response's body read, renders and effects included. */
export const settle = () =>
  act(async () => {
    for (let step = 0; step < 20; step += 1) await Promise.resolve();
  });

export async function answerSignIn(index: number, answer: Response) {
  signIns[index]?.(answer);
  await settle();
  await settle();
}

let mounted: { container: HTMLDivElement; root: Root; router: ReturnType<typeof createMemoryRouter> } | null = null;

/** The page's routes as App mounts them: the theme, the real session provider, then the window's router. */
export async function mountAuthPage(routes: RouteObject[], entry: InitialEntry) {
  const router = createMemoryRouter(routes, { initialEntries: [entry] });
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  mounted = { container, root, router };
  await act(async () => {
    root.render(
      createElement(
        ThemeProvider,
        null,
        createElement(SessionProvider, null, createElement(RouterProvider, { router })),
      ),
    );
    await Promise.resolve();
  });
  await settle();
  return { container, router };
}

/** Stubs fetch before each test and forgets the sign-ins sent; unmounts the page after it. */
export function withAuthFetch() {
  beforeEach(async () => {
    Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
    await i18n.changeLanguage("en");
    vi.stubGlobal("fetch", fetchStub);
    signIns.length = 0;
  });
  afterEach(() => {
    const page = mounted;
    mounted = null;
    if (page !== null) {
      act(() => {
        page.root.unmount();
      });
      page.container.remove();
      page.router.dispose();
    }
    fetchStub.mockClear();
    vi.unstubAllGlobals();
  });
}
