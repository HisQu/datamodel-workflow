// @vitest-environment happy-dom
// Spec: #339 (the session owner guards a second sign-in): the sign-in form on the real session provider, with only the
// browser's fetch stubbed. A sign-in that succeeds leaves the form signed in; a wrong password shows the server's
// reason and the form stays usable; a second sign-in while the first is unanswered, from the same page opened again
// after a link the running form leaves live, sends no second request. LoginForm.test.ts covers the companion
// continuation on a doubled session; this file adds the provider's own path and repeats none of it.
import { act, createElement } from "react";
import type { createMemoryRouter } from "react-router";
import { beforeEach, expect, it } from "vitest";
import i18n from "../../i18n";
import { appPaths } from "../../shared/routing/appPaths";
import {
  ACCOUNT,
  STARTED,
  answerSignIn,
  json,
  mountAuthPage,
  problem,
  settle,
  signIns,
  withAuthFetch,
} from "./authFetchTestFixture";
import LoginForm from "./LoginForm";

let container: HTMLDivElement;
let router: ReturnType<typeof createMemoryRouter>;

withAuthFetch();
beforeEach(async () => {
  ({ container, router } = await mountAuthPage(
    [
      { path: appPaths.login(), element: createElement(LoginForm) },
      { path: appPaths.forgotPassword(), element: createElement("p", null, "Fictional forgot page") },
      { path: appPaths.projects(), element: createElement("p", null, "Fictional projects page") },
    ],
    { pathname: appPaths.login(), state: { returnTo: appPaths.projects() } },
  ));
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
