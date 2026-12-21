// @vitest-environment happy-dom
// Spec: #339 (the session owner guards a second sign-in; design note accepted 21 Dec). An answer applies only to the
// state it was started for, and whoever waited looks again: the session check, the sign-in and the sign-out answered
// after the state moved on.
import { act } from "react";
import { expect, it, vi } from "vitest";
import { reportEndedSession } from "../api/http/sessionCredentials";
import { UiErrorException } from "../errors/uiError";
import SessionProvider from "./SessionProvider";
import {
  callbacks,
  checkAnswers,
  credentials,
  ERIKA,
  forgotten,
  type Held,
  MAX,
  mount,
  outcome,
  server,
  settle,
  tab,
  tabTag,
  unmount,
  withSessionProvider,
} from "./sessionProviderTestFixture";

vi.mock("../api/accountsApi", async () => (await import("./sessionProviderTestFixture")).ACCOUNTS_API_DOUBLE);
withSessionProvider(SessionProvider);

/** The old check's answers: a session found, none, or a failed check. */
const OLD_ANSWERS = [
  [
    "finds a session",
    (check: Held<unknown>) => {
      check.give(ERIKA);
    },
  ],
  [
    "finds none",
    (check: Held<unknown>) => {
      check.give(null);
    },
  ],
  [
    "fails",
    (check: Held<unknown>) => {
      check.fail(new UiErrorException({ kind: "serverUnreachable" }));
    },
  ],
] as const;

// Spec: #339 review B1 (rounds 1 and 2): each `checking` state current at a commit is one session check; an answer
// applies only to the state it was started for. A sign-in during the check that fails before any render goes back to
// a new check; the old check's answer, before or after the failure, changes nothing, and the new check's answer
// decides.
it.each(
  OLD_ANSWERS.flatMap(([answer, give]) =>
    [false, true].flatMap((oldFirst) => [false, true].map((strict) => ({ answer, give, oldFirst, strict }))),
  ),
)(
  "checks again after a failed sign-in; the old check $answer (first: $oldFirst, StrictMode: $strict)",
  async ({ give, oldFirst, strict }) => {
    if (strict) {
      unmount();
      await mount(true);
    }
    const oldCheck = server.checks.at(-1);
    if (oldCheck === undefined) throw new Error("No check ran");
    const checksBefore = server.checks.length;
    tab.rendered = [];
    let attempt = outcome(Promise.resolve());
    await act(async () => {
      attempt = outcome(tab.current.signIn(credentials));
      await callbacks();
      if (oldFirst) give(oldCheck);
      server.signIns[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
      await callbacks();
      if (!oldFirst) give(oldCheck);
      await callbacks();
    });
    expect(tab.rendered).not.toContain("signingIn");
    expect(attempt.error()).toEqual({ kind: "serverUnreachable" });
    expect(tab.current.session.status).toBe("checking");
    expect(server.checks).toHaveLength(checksBefore + 1);
    await checkAnswers(MAX);
    expect(tab.current.session).toEqual({ status: "signedIn", session: MAX });
    expect(tabTag()).toBe(MAX.sessionTag);
  },
);

// Spec: the check effect is keyed on the state (#339 review B1); it runs on every state change and returns at once
// outside `checking`, so a rename (#338) or the session's end while signed in sends no check.
it("starts no check when a signed-in session changes state", async () => {
  await checkAnswers(ERIKA);
  act(() => {
    tab.current.accountRenamed(ERIKA.account.userId, "Erika Umbenannt");
  });
  expect(tab.current.session).toMatchObject({
    status: "signedIn",
    session: { account: { displayName: "Erika Umbenannt" } },
  });
  expect(server.checks).toHaveLength(1);
  act(() => {
    reportEndedSession();
  });
  expect(tab.current.session.status).toBe("expired");
  expect(server.checks).toHaveLength(1);
});

// Spec: #339 review B2: sign-out runs once at a time. Two overlapping calls send one sign-out and forget the account
// once, and a sign-in after it keeps its new session: no late answer of the old session signs it out.
it("runs one sign-out for two overlapping calls, and a sign-in after it keeps its session", async () => {
  await checkAnswers(ERIKA);
  const first = outcome(tab.current.signOut());
  const second = outcome(tab.current.signOut());
  await settle();
  expect(server.signOuts).toHaveLength(1);
  server.signOuts[0]?.give(undefined);
  await settle();
  expect([first.error(), second.error()]).toEqual(["resolved", "resolved"]);
  expect(forgotten).toHaveBeenCalledExactlyOnceWith(ERIKA.account.userId);
  const attempt = outcome(tab.current.signIn(credentials));
  await settle();
  server.signIns[0]?.give(MAX);
  await settle();
  expect(attempt.error()).toBe("resolved");
  expect(tab.current.session).toEqual({ status: "signedIn", session: MAX });
  expect(tabTag()).toBe(MAX.sessionTag);
  expect(server.cookie).toBe(MAX.sessionTag);
});

// Spec: #339 review B2: a sign-in waits only while a sign-out runs and looks again after it; called in one turn with a
// sign-out, the one that comes second is refused before it sends anything.
it("refuses a sign-out called right after a sign-in in an expired tab, before it sends", async () => {
  await checkAnswers(ERIKA);
  act(() => {
    reportEndedSession();
  });
  let signingIn = outcome(Promise.resolve());
  let signingOut = outcome(Promise.resolve());
  await act(async () => {
    signingIn = outcome(tab.current.signIn(credentials));
    signingOut = outcome(tab.current.signOut());
    await callbacks();
  });
  expect(signingOut.error()).toBe("IllegalStateTransitionError");
  expect(server.signOuts).toHaveLength(0);
  server.signIns[0]?.give(MAX);
  await settle();
  expect(signingIn.error()).toBe("resolved");
  expect(tab.current.session).toEqual({ status: "signedIn", session: MAX });
  expect(tabTag()).toBe(server.cookie);
});

it("gives both callers of one failed sign-out its error, and a second sign-out runs afresh", async () => {
  await checkAnswers(ERIKA);
  const first = outcome(tab.current.signOut());
  const second = outcome(tab.current.signOut());
  await settle();
  server.signOuts[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  expect([first.error(), second.error()]).toEqual([{ kind: "serverUnreachable" }, { kind: "serverUnreachable" }]);
  expect(tab.current.session).toEqual({ status: "signedIn", session: ERIKA });
  const retry = outcome(tab.current.signOut());
  await settle();
  expect(server.signOuts).toHaveLength(2);
  server.signOuts[1]?.give(undefined);
  await settle();
  expect(retry.error()).toBe("resolved");
  expect(tab.current.session.status).toBe("signedOut");
  expect(forgotten).toHaveBeenCalledExactlyOnceWith(ERIKA.account.userId);
});

/**
 * Spec: #339, the provider's rule (orchestrator, 21 Dec): an answer applies only to the state it was started for. Each
 * operation the provider sends, answered after the state moved on, in every state it can have moved to; nothing changes
 * and nothing throws (a throw in an answer's callback fails the run as an unhandled rejection).
 *
 * | Operation | Moved on to | Here |
 * |---|---|---|
 * | session check | signingIn, a new checking, signedIn, expired, signedOut (no render between) | the table below |
 * | session check | checkFailed (only after a render, so the old check was also aborted) | the table below |
 * | session check | checking again by retry, while the old check runs | reachable (round 3): dropped, the |
 * |   |   | retried check alone decides (its own test below) |
 * | sign-in | any state | unreachable: the machine leaves signingIn only by the sign-in's own answer |
 * |   |   | (sessionMachine.test, "signingIn is left only by its own answer"); a sign-out and a second |
 * |   |   | sign-in are refused there (SessionProvider.signIn.test) |
 * | sign-out | signedIn of its account, or expired | not moved on: still its session, the sign-out applies |
 * |   |   | ("completes a sign-out whose session ended", SessionProvider.test) |
 * | sign-out | signingIn, signedIn of another, checking, | unreachable: a sign-in waits while it runs (above), no |
 * |   | checkFailed, signedOut | check runs from signedIn or expired, and only the sign-out itself signs out |
 */
const MOVED_TO: Record<string, unknown> = {
  signingIn: { status: "signingIn", resume: { status: "checking" } },
  signedIn: { status: "signedIn", session: MAX },
  expired: { status: "expired" },
  signedOut: { status: "signedOut" },
};
const MOVES: readonly (readonly [string, () => Promise<void>])[] = [
  [
    "signingIn",
    async () => {
      void tab.current.signIn(credentials).catch(() => undefined);
      await callbacks();
    },
  ],
  [
    "signedIn",
    async () => {
      void tab.current.signIn(credentials);
      await callbacks();
      server.signIns[0]?.give(MAX);
      await callbacks();
    },
  ],
  [
    "expired",
    async () => {
      void tab.current.signIn(credentials);
      await callbacks();
      server.signIns[0]?.give(MAX);
      await callbacks();
      reportEndedSession();
    },
  ],
  [
    "signedOut",
    async () => {
      void tab.current.signIn(credentials);
      await callbacks();
      server.signIns[0]?.give(MAX);
      await callbacks();
      void tab.current.signOut();
      await callbacks();
      server.signOuts[0]?.give(undefined);
      await callbacks();
    },
  ],
];

it.each(OLD_ANSWERS.flatMap(([answer, give]) => MOVES.map(([movedTo, move]) => ({ answer, give, movedTo, move }))))(
  "drops a check's answer once the state moved on to $movedTo, before a render: it $answer",
  async ({ give, movedTo, move }) => {
    const oldCheck = server.checks[0];
    if (oldCheck === undefined) throw new Error("No check ran");
    await act(async () => {
      await move();
      give(oldCheck);
      await callbacks();
    });
    // What the moves alone lead to: no render came between, so only the state the provider holds can tell.
    expect(tab.current.session).toEqual(MOVED_TO[movedTo]);
    expect(tabTag()).toBe(movedTo === "signedIn" ? MAX.sessionTag : null);
    expect(server.checks).toHaveLength(1);
  },
);

it.each(OLD_ANSWERS)("drops a check's answer once a newer check failed: it %s", async (_answer, give) => {
  const oldCheck = server.checks[0];
  if (oldCheck === undefined) throw new Error("No check ran");
  const attempt = outcome(tab.current.signIn(credentials));
  await settle();
  server.signIns[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  server.checks[1]?.fail(new UiErrorException({ kind: "serverTimedOut" }));
  await settle();
  const failed = tab.current.session;
  expect(failed).toEqual({ status: "checkFailed", error: { kind: "serverTimedOut" } });
  give(oldCheck);
  await settle();
  expect(attempt.error()).toEqual({ kind: "serverUnreachable" });
  expect(tab.current.session).toBe(failed);
});

it("drops an old check's answer while a retried check runs, and the retried check decides", async () => {
  const oldCheck = server.checks[0];
  if (oldCheck === undefined) throw new Error("No check ran");
  void tab.current.signIn(credentials).catch(() => undefined);
  await settle();
  server.signIns[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  server.checks[1]?.fail(new UiErrorException({ kind: "serverTimedOut" }));
  await settle();
  act(() => {
    tab.current.retrySessionCheck();
  });
  await settle();
  expect(server.checks).toHaveLength(3);
  oldCheck.give(ERIKA);
  await settle();
  expect(tab.current.session.status).toBe("checking");
  await checkAnswers(MAX);
  expect(tab.current.session).toEqual({ status: "signedIn", session: MAX });
});

// Spec: the contract at SessionState (#339 review r3 S1): a `checking` state superseded before a commit sends no check;
// the last one decides.
it("sends one check for two failed sign-ins before one render, and adopts that check's answer", async () => {
  expect(server.checks).toHaveLength(1);
  await act(async () => {
    const first = tab.current.signIn(credentials).catch(() => undefined);
    await callbacks();
    server.signIns[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
    await first;
    const second = tab.current.signIn(credentials).catch(() => undefined);
    await callbacks();
    server.signIns[1]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
    await second;
  });
  expect(server.signIns).toHaveLength(2);
  expect(server.checks).toHaveLength(2);
  await checkAnswers(MAX);
  expect(tab.current.session).toEqual({ status: "signedIn", session: MAX });
});

// Spec: #339 review r3 T1: whoever waited looks again before acting. A sign-out that started while a sign-in waited for
// the one before is waited for too.
it("waits again for a sign-out started when the one it waited for failed", async () => {
  await checkAnswers(ERIKA);
  let retry = outcome(Promise.resolve());
  const first = tab.current.signOut().catch(() => {
    retry = outcome(tab.current.signOut());
  });
  const attempt = outcome(tab.current.signIn(credentials));
  await settle();
  server.signOuts[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await act(async () => {
    await first;
  });
  await settle();
  expect(server.signOuts).toHaveLength(2);
  expect(attempt.error()).toBe("pending");
  expect(server.signIns).toHaveLength(0);
  server.signOuts[1]?.give(undefined);
  await settle();
  expect(retry.error()).toBe("resolved");
  expect(server.signIns).toHaveLength(1);
  server.signIns[0]?.give(MAX);
  await settle();
  expect(attempt.error()).toBe("resolved");
  expect(tab.current.session).toEqual({ status: "signedIn", session: MAX });
});
