// @vitest-environment happy-dom
// Spec: #339 (the session owner guards a second sign-in): the sign-in form on the real session provider, with only the
// browser's fetch stubbed. A sign-in that succeeds leaves the form signed in; a wrong password shows the server's
// reason and the form stays usable; a second sign-in while the first is unanswered, from the same page opened again
// after a link the running form leaves live, sends no second request. LoginForm.test.ts covers the companion
// continuation on a doubled session; this file adds the provider's own path and repeats none of it.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import SessionProvider from "../../session/SessionProvider";
import { appPaths } from "../../shared/routing/appPaths";
import ThemeProvider from "../../theme/ThemeProvider";
import LoginForm from "./LoginForm";

const ACCOUNT = { id: "fictional-user", email: "ida@example.org", display_name: "Ida Fiktiv", account_role: "member" };
const STARTED = {
  session: {
    user: ACCOUNT,
    csrf_token: "fictional-csrf",
    session_tag: "fictional-tag",
    expires_at: "2026-12-31T10:00:00Z",
    decisions: [],
    lists_every_project: false,
  },
};
const problem = (code: string, status: number) =>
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
const json = (body: object, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

/** The sign-ins sent, each answered when the test chooses. */
let signIns: ((answer: Response) => void)[] = [];
const fetchMock = vi.fn<typeof fetch>((input, init) => {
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

let container: HTMLDivElement;
let root: Root;
let router: ReturnType<typeof createMemoryRouter>;
const settle = () => act(() => new Promise<void>((resolve) => setTimeout(resolve, 0)));

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.stubGlobal("fetch", fetchMock);
  signIns = [];
  router = createMemoryRouter(
    [
      { path: appPaths.login(), element: createElement(LoginForm) },
      { path: appPaths.forgotPassword(), element: createElement("p", null, "Fictional forgot page") },
      { path: appPaths.projects(), element: createElement("p", null, "Fictional projects page") },
    ],
    { initialEntries: [{ pathname: appPaths.login(), state: { returnTo: appPaths.projects() } }] },
  );
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => {
    // As App mounts them: the theme, the session, then the window's router.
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
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  router.dispose();
  fetchMock.mockClear();
  vi.unstubAllGlobals();
});

function field(selector: string): HTMLInputElement {
  const found = container.querySelector<HTMLInputElement>(selector);
  if (found === null) throw new Error(`No field ${selector}`);
  return found;
}

async function submit(password: string) {
  await act(async () => {
    for (const [selector, value] of [
      ["input[type=email]", ACCOUNT.email],
      ["input[type=password]", password],
    ] as const) {
      const input = field(selector);
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, value);
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }
    await Promise.resolve();
  });
  await act(async () => {
    container.querySelector("form")?.requestSubmit();
    await Promise.resolve();
  });
  await settle();
}

async function answerSignIn(index: number, answer: Response) {
  signIns[index]?.(answer);
  await settle();
  await settle();
}

it("signs the person in and leaves the form", async () => {
  await submit("fictional-password");
  expect(signIns).toHaveLength(1);
  await answerSignIn(0, json(STARTED, 201));
  expect(router.state.location.pathname).toBe(appPaths.projects());
  expect(container.textContent).toContain("Fictional projects page");
});

it("shows the server's reason for a wrong password, and a second try signs in", async () => {
  await submit("fictional-wrong-password");
  await answerSignIn(0, problem("invalid_credentials", 401));
  expect(router.state.location.pathname).toBe(appPaths.login());
  expect(container.textContent).toContain(i18n.t("errors.problem.invalid_credentials.title"));
  expect(field("input[type=password]").closest("fieldset")?.disabled).toBe(false);
  await submit("fictional-password");
  expect(signIns).toHaveLength(2);
  await answerSignIn(1, json(STARTED, 201));
  expect(router.state.location.pathname).toBe(appPaths.projects());
});

it("sends one sign-in when the page, left by a live link and opened again, is submitted while one runs", async () => {
  await submit("fictional-password");
  await act(async () => {
    [...container.querySelectorAll("a")].find((link) => link.textContent === i18n.t("login.forgotPassword"))?.click();
    await Promise.resolve();
  });
  expect(router.state.location.pathname).toBe(appPaths.forgotPassword());
  await act(async () => {
    await router.navigate(-1);
  });
  await submit("fictional-password");
  expect(signIns).toHaveLength(1);
  expect(container.textContent).toContain(i18n.t("errors.signInRefused.signInRunning.message"));
  await answerSignIn(0, json(STARTED, 201));
  expect(router.state.location.pathname).toBe(appPaths.projects());
});
