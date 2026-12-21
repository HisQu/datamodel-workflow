// @vitest-environment happy-dom
// Spec: #339 (the session owner guards a second sign-in; design note accepted 21 Dec). Who may sign in, and when: one sign-in at a time, never
// from a held session, and only an operation that was sent counts as running.
import { act } from "react";
import { expect, it, vi } from "vitest";
import { UiErrorException } from "../errors/uiError";
import SessionProvider from "./SessionProvider";
import {
  callbacks,
  checkAnswers,
  credentials,
  ERIKA,
  MAX,
  outcome,
  server,
  settle,
  tab,
  tabTag,
  withSessionProvider,
} from "./sessionProviderTestFixture";

vi.mock("../api/accountsApi", async () => (await import("./sessionProviderTestFixture")).ACCOUNTS_API_DOUBLE);
withSessionProvider(SessionProvider);

it("refuses a second sign-in while one runs: one sign-in is sent and the tab holds its session", async () => {
  await checkAnswers(null);
  const first = outcome(tab.current.signIn(credentials));
  await settle();
  const second = outcome(tab.current.signIn(credentials));
  await settle();
  expect(second.error()).toEqual({ kind: "signInRefused", reason: "signInRunning" });
  expect(server.signIns).toHaveLength(1);
  server.signIns[0]?.give(ERIKA);
  await settle();
  expect(first.error()).toBe("resolved");
  expect(tab.current.session).toEqual({ status: "signedIn", session: ERIKA });
  expect(tabTag()).toBe(server.cookie);
});

it("refuses a sign-in in a tab that holds a session, naming the tab's own account, and sends nothing", async () => {
  await checkAnswers(ERIKA);
  const attempt = outcome(tab.current.signIn(credentials));
  await settle();
  expect(attempt.error()).toEqual({ kind: "signInRefused", reason: "alreadySignedIn", email: "erika@example.org" });
  expect(server.signIns).toHaveLength(0);
  expect(tabTag()).toBe(ERIKA.sessionTag);
});

it.each([
  ["before", true],
  ["after", false],
])("lets a sign-in during the check win when the check finds another session %s it", async (_when, checkFirst) => {
  const attempt = outcome(tab.current.signIn(credentials));
  await settle();
  expect(tab.current.session.status).toBe("signingIn");
  if (checkFirst) await checkAnswers(ERIKA);
  server.signIns[0]?.give(MAX);
  await settle();
  if (!checkFirst) await checkAnswers(ERIKA);
  expect(attempt.error()).toBe("resolved");
  expect(tab.current.session).toEqual({ status: "signedIn", session: MAX });
  expect(tabTag()).toBe(server.cookie);
});

// Spec: the orchestrator's answer of 21 Dec: a tab whose check failed holds no session, as one still checking, so it
// may sign in; refusing would take away what a reload gives today.
it("signs in after the session check failed", async () => {
  server.checks[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  expect(tab.current.session.status).toBe("checkFailed");
  const attempt = outcome(tab.current.signIn(credentials));
  await settle();
  server.signIns[0]?.give(MAX);
  await settle();
  expect(attempt.error()).toBe("resolved");
  expect(tab.current.session).toEqual({ status: "signedIn", session: MAX });
  expect(tabTag()).toBe(server.cookie);
});

it("refuses a sign-in that waited for a sign-out which failed, so the tab keeps its session and its cookie", async () => {
  await checkAnswers(ERIKA);
  const signingOut = outcome(tab.current.signOut());
  const attempt = outcome(tab.current.signIn(credentials));
  await settle();
  expect(server.signIns).toHaveLength(0);
  server.signOuts[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  expect(signingOut.error()).toEqual({ kind: "serverUnreachable" });
  expect(attempt.error()).toEqual({ kind: "signInRefused", reason: "alreadySignedIn", email: "erika@example.org" });
  expect(server.signIns).toHaveLength(0);
  expect(tab.current.session).toEqual({ status: "signedIn", session: ERIKA });
});

it("goes back to checking after a failed sign-in started during the check, and checks again", async () => {
  const attempt = outcome(tab.current.signIn(credentials));
  await settle();
  server.signIns[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  expect(attempt.error()).toEqual({ kind: "serverUnreachable" });
  expect(tab.current.session.status).toBe("checking");
  expect(server.checks).toHaveLength(2);
  await checkAnswers(ERIKA);
  expect(tab.current.session).toEqual({ status: "signedIn", session: ERIKA });
});

it("sends no sign-out while a sign-in runs", async () => {
  await checkAnswers(null);
  void tab.current.signIn(credentials);
  await settle();
  const signingOut = outcome(tab.current.signOut());
  await settle();
  expect(signingOut.error()).toBe("IllegalStateTransitionError");
  expect(server.signOuts).toHaveLength(0);
  expect(tab.current.session.status).toBe("signingIn");
});

it("lets a sign-in called in the same stack as the check's answer win", async () => {
  let attempt = outcome(Promise.resolve());
  await act(async () => {
    server.checks[0]?.give(ERIKA);
    attempt = outcome(tab.current.signIn(credentials));
    await callbacks();
  });
  expect(server.signIns).toHaveLength(1);
  server.signIns[0]?.give(MAX);
  await settle();
  expect(attempt.error()).toBe("resolved");
  expect(tab.current.session).toEqual({ status: "signedIn", session: MAX });
  expect(tabTag()).toBe(server.cookie);
});

// Spec: #339 review r3 B1, the provider's rule: only an operation that was sent counts as running. A sign-out the
// machine refuses publishes nothing, so a second sign-in is refused at once and only one sign-in is sent.
it.each([
  ["fails", false],
  ["succeeds", true],
])("refuses the second of two sign-ins around a refused sign-out; the first %s", async (_case, succeeds) => {
  await checkAnswers(null);
  let first = outcome(Promise.resolve());
  let signingOut = outcome(Promise.resolve());
  let second = outcome(Promise.resolve());
  // All in one stack, as round 3 found it: the first sign-in's answer comes before anyone waiting could look again.
  await act(async () => {
    first = outcome(tab.current.signIn(credentials));
    if (succeeds) server.signIns[0]?.give(MAX);
    signingOut = outcome(tab.current.signOut());
    second = outcome(tab.current.signIn(credentials));
    if (!succeeds) server.signIns[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
    await callbacks();
  });
  await settle();
  expect(signingOut.error()).toBe("IllegalStateTransitionError");
  expect(second.error()).toEqual({ kind: "signInRefused", reason: "signInRunning" });
  expect(server.signIns).toHaveLength(1);
  expect(server.signOuts).toHaveLength(0);
  expect(first.error()).toEqual(succeeds ? "resolved" : { kind: "serverUnreachable" });
  expect(tab.current.session.status).toBe(succeeds ? "signedIn" : "signedOut");
});

it("sends the sign-in when a refused sign-out, a sign-in and the check's answer come in one stack", async () => {
  let attempt = outcome(Promise.resolve());
  await act(async () => {
    void tab.current.signOut().catch(() => undefined);
    attempt = outcome(tab.current.signIn(credentials));
    server.checks[0]?.give(ERIKA);
    await callbacks();
  });
  expect(server.signOuts).toHaveLength(0);
  expect(server.signIns).toHaveLength(1);
  server.signIns[0]?.give(MAX);
  await settle();
  expect(attempt.error()).toBe("resolved");
  expect(tab.current.session).toEqual({ status: "signedIn", session: MAX });
});
