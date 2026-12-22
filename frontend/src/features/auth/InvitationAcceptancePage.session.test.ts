// @vitest-environment happy-dom
// Spec: #339 with #335's review findings F1 and B1: the invitation page on the real session provider, with only the
// browser's fetch stubbed; whether accepting signs the person in is the session owner's decision. A tab that holds a
// session keeps it and sends no sign-in; a second invitation's form, opened while the first one's sign-in runs, sends
// no second sign-in; a session check still unanswered at acceptance is superseded, so the tab names the session the
// sign-in set in the browser's cookie. InvitationAcceptancePage.test.ts covers the page's own steps on a doubled
// session; this file repeats none of them.
import { act, createElement } from "react";
import type { createMemoryRouter } from "react-router";
import { beforeEach, expect, it } from "vitest";
import { SESSION_TAG_HEADER, sessionHeadersForRequest } from "../../api/http/sessionCredentials";
import i18n from "../../i18n";
import { appPaths } from "../../shared/routing/appPaths";
import {
  ACCOUNT,
  STARTED,
  answerSignIn,
  checks,
  json,
  mountAuthPage,
  server,
  settle,
  signIns,
  withAuthFetch,
} from "./authFetchTestFixture";
import InvitationAcceptancePage from "./InvitationAcceptancePage";

/** Another fictional account's session, which the browser's cookie held before the page opened. */
const OTHER_EMAIL = "erika@example.org";
const FOUND = {
  ...STARTED.session,
  user: { ...ACCOUNT, id: "fictional-other", email: OTHER_EMAIL },
  session_tag: "fictional-found-tag",
};

let container: HTMLDivElement;
let router: ReturnType<typeof createMemoryRouter>;

/** The first and the second link's invitees, in the order the page asks about them. */
const INVITEES = [ACCOUNT.email, "iris@example.org"];
const preview = (email: string) => ({
  id: `fictional-invitation-${email}`,
  email,
  account_role: "member",
  state: "pending",
  expires_at: "2026-12-31T10:00:00Z",
  invited_by_name: "Ada Fiktiv",
  project_name: null,
  group_names: [],
  holding: null,
  joins: [],
  kind_words: {
    core: "https://example.org/fictional-core#",
    terms: [],
    item_kinds: {},
    step_kinds: {},
    step_kind_axes: {},
  },
});

withAuthFetch();
beforeEach(() => {
  const [previewed, accepted] = [[...INVITEES], [...INVITEES]];
  server.pageAnswers.set("POST /api/accounts/invitations/preview", () =>
    json({ state: "pending", preview: preview(previewed.shift() ?? "") }),
  );
  server.pageAnswers.set("POST /api/accounts/invitations/acceptance", () =>
    json({ user: { email: accepted.shift() ?? "" }, waits_for: null }, 201),
  );
});

const open = async () => {
  ({ container, router } = await mountAuthPage(
    [
      { path: appPaths.invitationAcceptance(), element: createElement(InvitationAcceptancePage) },
      { path: appPaths.login(), element: createElement("p", null, "Fictional sign-in page") },
    ],
    `${appPaths.invitationAcceptance()}#token=first`,
  ));
};

async function accept() {
  await act(async () => {
    for (const [id, value] of [
      ["invitation-name", "Ida Invited"],
      ["invitation-password", "fictional-password-1234"],
      ["invitation-confirmation", "fictional-password-1234"],
    ] as const) {
      const input = container.querySelector<HTMLInputElement>(`#${id}`);
      if (input === null) throw new Error(`No field ${id}`);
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
  await settle();
}

const tabTag = () => sessionHeadersForRequest("GET").find(([name]) => name === SESSION_TAG_HEADER)?.[1] ?? null;

it("keeps the session the tab holds: no sign-in is sent, and the page names its account", async () => {
  server.found = FOUND;
  await open();
  await accept();
  expect(signIns).toHaveLength(0);
  expect(router.state.location.pathname).toBe(appPaths.invitationAcceptance());
  expect(container.textContent).toContain(i18n.t("invitation.ready"));
  expect(container.textContent).toContain(
    i18n.t("errors.signInRefused.alreadySignedIn.message", { email: OTHER_EMAIL }),
  );
  expect(tabTag()).toBe(FOUND.session_tag);
});

it("sends one sign-in when a second invitation's form is accepted while the first one's sign-in runs", async () => {
  await open();
  await accept();
  expect(signIns).toHaveLength(1);
  await act(async () => {
    await router.navigate(`${appPaths.invitationAcceptance()}#token=second`);
  });
  await settle();
  await accept();
  expect(signIns).toHaveLength(1);
  expect(container.textContent).toContain(i18n.t("invitation.ready"));
  expect(container.textContent).toContain(i18n.t("errors.signInRefused.signInRunning.message"));
  await answerSignIn(0, json(STARTED, 201));
  // The first form was left, so its sign-in sends no one on; the tab holds the session it set.
  expect(router.state.location.hash).toBe("#token=second");
  expect(tabTag()).toBe(STARTED.session.session_tag);
});

it("supersedes a check unanswered at acceptance: the tab names the session the sign-in set", async () => {
  server.holdChecks = true;
  await open();
  expect(checks).toHaveLength(1);
  await accept();
  expect(signIns).toHaveLength(1);
  // The check was sent before the sign-in set the cookie; its answer names the session the cookie held then.
  checks[0]?.(json(FOUND));
  await settle();
  await answerSignIn(0, json(STARTED, 201));
  expect(tabTag()).toBe(STARTED.session.session_tag);
  expect(router.state.location.pathname).toBe(appPaths.login());
});
