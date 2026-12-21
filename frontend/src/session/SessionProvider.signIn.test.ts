// @vitest-environment happy-dom
// Spec: #339 (the session owner guards a second sign-in; design note accepted 21 Dec). The real provider and machine,
// with the account API's answers held until the test gives them. The browser's cookie is the session of the last
// answered sign-in (the server sets it unconditionally, accounts.md Transports); the tab's session is the tag its
// requests name. No sign-in may leave the two belonging to different people.
import { act, createElement, StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { allowing } from "../api/access/decisionFixtures";
import type { BrowserSession } from "../api/accountsApi";
import { reportEndedSession, SESSION_TAG_HEADER, sessionHeadersForRequest } from "../api/http/sessionCredentials";
import { UiErrorException, type UiError } from "../errors/uiError";
import SessionProvider from "./SessionProvider";
import { useSession, type SessionContextValue } from "./sessionContext";
import { onSignOut } from "./signOutCleanups";

const sessionOf = (name: string): BrowserSession => ({
  account: { userId: `fictional-${name}`, email: `${name}@example.org`, displayName: name, accountRole: "member" },
  csrfToken: `fictional-csrf-${name}`,
  sessionTag: `fictional-tag-${name}`,
  expiresAt: "2026-12-31T10:00:00Z",
  decisions: allowing([]),
  listsEveryProject: false,
});
const ERIKA = sessionOf("erika");
const MAX = sessionOf("max");

/** An answer the test gives when it chooses. */
interface Held<T> {
  readonly promise: Promise<T>;
  readonly give: (value: T) => void;
  readonly fail: (error: unknown) => void;
}
function held<T>(): Held<T> {
  let give: (value: T) => void = () => undefined;
  let fail: (error: unknown) => void = () => undefined;
  const promise = new Promise<T>((resolve, reject) => {
    give = resolve;
    fail = reject;
  });
  return { promise, give, fail };
}

const server = vi.hoisted(() => ({
  checks: [] as Held<unknown>[],
  signIns: [] as Held<unknown>[],
  signOuts: [] as Held<undefined>[],
  cookie: null as string | null,
}));
vi.mock("../api/accountsApi", () => ({
  readCurrentSession: () => {
    const answer = held<unknown>();
    server.checks.push(answer);
    return answer.promise;
  },
  startSession: () => {
    const answer = held<unknown>();
    server.signIns.push(answer);
    return answer.promise.then((started) => {
      server.cookie = (started as BrowserSession).sessionTag;
      return started;
    });
  },
  endCurrentSession: () => {
    const answer = held<undefined>();
    server.signOuts.push(answer);
    return answer.promise;
  },
}));

const forgotten = vi.fn<(userId: string) => void>();
onSignOut(forgotten);

let root: Root;
let current: SessionContextValue;
/** The session states the provider rendered, in order. */
let rendered: string[] = [];
function Probe({ seen }: { seen: (value: SessionContextValue) => void }) {
  seen(useSession());
  return null;
}
const keep = (value: SessionContextValue) => {
  current = value;
  rendered.push(value.session.status);
};
const tabTag = () => sessionHeadersForRequest("GET").find(([name]) => name === SESSION_TAG_HEADER)?.[1] ?? null;
const settle = () => act(() => new Promise<void>((resolve) => setTimeout(resolve, 0)));
const credentials = { email: "fictional@example.org", password: "fictional-password" };

/** How a call ended so far: still pending, resolved, its typed error, or the name of any other error. */
/** `"pending"`, `"resolved"`, an error's name, or its typed error. */
type Outcome = string | UiError;
function outcome(call: Promise<void>): { readonly error: () => Outcome } {
  let seen: Outcome = "pending";
  call.then(
    () => {
      seen = "resolved";
    },
    (caught: unknown) => {
      seen = caught instanceof UiErrorException ? caught.uiError : caught instanceof Error ? caught.name : "thrown";
    },
  );
  return { error: () => seen };
}

async function mount(strict: boolean) {
  root = createRoot(document.createElement("div"));
  const provider = createElement(SessionProvider, null, createElement(Probe, { seen: keep }));
  await act(async () => {
    root.render(strict ? createElement(StrictMode, null, provider) : provider);
    await Promise.resolve();
  });
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  server.checks = [];
  server.signIns = [];
  server.signOuts = [];
  server.cookie = null;
  rendered = [];
  forgotten.mockReset();
  await mount(false);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
});

async function checkAnswers(found: BrowserSession | null) {
  server.checks.at(-1)?.give(found);
  await settle();
}

it("refuses a second sign-in while one runs: one sign-in is sent and the tab holds its session", async () => {
  await checkAnswers(null);
  const first = outcome(current.signIn(credentials));
  await settle();
  const second = outcome(current.signIn(credentials));
  await settle();
  expect(second.error()).toEqual({ kind: "signInRefused", reason: "signInRunning" });
  expect(server.signIns).toHaveLength(1);
  server.signIns[0]?.give(ERIKA);
  await settle();
  expect(first.error()).toBe("resolved");
  expect(current.session).toEqual({ status: "signedIn", session: ERIKA });
  expect(tabTag()).toBe(server.cookie);
});

it("refuses a sign-in in a tab that holds a session, naming the tab's own account, and sends nothing", async () => {
  await checkAnswers(ERIKA);
  const attempt = outcome(current.signIn(credentials));
  await settle();
  expect(attempt.error()).toEqual({ kind: "signInRefused", reason: "alreadySignedIn", email: "erika@example.org" });
  expect(server.signIns).toHaveLength(0);
  expect(tabTag()).toBe(ERIKA.sessionTag);
});

it.each([
  ["before", true],
  ["after", false],
])("lets a sign-in during the check win when the check finds another session %s it", async (_when, checkFirst) => {
  const attempt = outcome(current.signIn(credentials));
  await settle();
  expect(current.session.status).toBe("signingIn");
  if (checkFirst) await checkAnswers(ERIKA);
  server.signIns[0]?.give(MAX);
  await settle();
  if (!checkFirst) await checkAnswers(ERIKA);
  expect(attempt.error()).toBe("resolved");
  expect(current.session).toEqual({ status: "signedIn", session: MAX });
  expect(tabTag()).toBe(server.cookie);
});

// Spec: the orchestrator's answer of 21 Dec: a tab whose check failed holds no session, as one still checking, so it
// may sign in; refusing would take away what a reload gives today.
it("signs in after the session check failed", async () => {
  server.checks[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  expect(current.session.status).toBe("checkFailed");
  const attempt = outcome(current.signIn(credentials));
  await settle();
  server.signIns[0]?.give(MAX);
  await settle();
  expect(attempt.error()).toBe("resolved");
  expect(current.session).toEqual({ status: "signedIn", session: MAX });
  expect(tabTag()).toBe(server.cookie);
});

it("refuses a sign-in that waited for a sign-out which failed, so the tab keeps its session and its cookie", async () => {
  await checkAnswers(ERIKA);
  const signingOut = outcome(current.signOut());
  const attempt = outcome(current.signIn(credentials));
  await settle();
  expect(server.signIns).toHaveLength(0);
  server.signOuts[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  expect(signingOut.error()).toEqual({ kind: "serverUnreachable" });
  expect(attempt.error()).toEqual({ kind: "signInRefused", reason: "alreadySignedIn", email: "erika@example.org" });
  expect(server.signIns).toHaveLength(0);
  expect(current.session).toEqual({ status: "signedIn", session: ERIKA });
});

it("goes back to checking after a failed sign-in started during the check, and checks again", async () => {
  const attempt = outcome(current.signIn(credentials));
  await settle();
  server.signIns[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  expect(attempt.error()).toEqual({ kind: "serverUnreachable" });
  expect(current.session.status).toBe("checking");
  expect(server.checks).toHaveLength(2);
  await checkAnswers(ERIKA);
  expect(current.session).toEqual({ status: "signedIn", session: ERIKA });
});

it("sends no sign-out while a sign-in runs", async () => {
  await checkAnswers(null);
  void current.signIn(credentials);
  await settle();
  const signingOut = outcome(current.signOut());
  await settle();
  expect(signingOut.error()).toBe("IllegalStateTransitionError");
  expect(server.signOuts).toHaveLength(0);
  expect(current.session.status).toBe("signingIn");
});

/** Lets pending promise callbacks run, with no render in between when called inside one `act`. */
async function callbacks() {
  for (let step = 0; step < 6; step += 1) await Promise.resolve();
}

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

// Spec: #339 review B1 (rounds 1 and 2): every new `checking` state is one session check, and an answer applies only
// to the state it was started for. A sign-in during the check that fails before any render goes back to a new check;
// the old check's answer, before or after the failure, changes nothing, and the new check's answer decides.
it.each(
  OLD_ANSWERS.flatMap(([answer, give]) =>
    [false, true].flatMap((oldFirst) => [false, true].map((strict) => ({ answer, give, oldFirst, strict }))),
  ),
)(
  "checks again after a failed sign-in; the old check $answer (first: $oldFirst, StrictMode: $strict)",
  async ({ give, oldFirst, strict }) => {
    if (strict) {
      act(() => {
        root.unmount();
      });
      await mount(true);
    }
    const oldCheck = server.checks.at(-1);
    if (oldCheck === undefined) throw new Error("No check ran");
    const checksBefore = server.checks.length;
    rendered = [];
    let attempt = outcome(Promise.resolve());
    await act(async () => {
      attempt = outcome(current.signIn(credentials));
      await callbacks();
      if (oldFirst) give(oldCheck);
      server.signIns[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
      await callbacks();
      if (!oldFirst) give(oldCheck);
      await callbacks();
    });
    expect(rendered).not.toContain("signingIn");
    expect(attempt.error()).toEqual({ kind: "serverUnreachable" });
    expect(current.session.status).toBe("checking");
    expect(server.checks).toHaveLength(checksBefore + 1);
    await checkAnswers(MAX);
    expect(current.session).toEqual({ status: "signedIn", session: MAX });
    expect(tabTag()).toBe(MAX.sessionTag);
  },
);

it("starts no check when a signed-in session changes state", async () => {
  await checkAnswers(ERIKA);
  act(() => {
    reportEndedSession();
  });
  expect(current.session.status).toBe("expired");
  expect(server.checks).toHaveLength(1);
});

// Spec: #339 review B2: sign-out runs once at a time. Two overlapping calls send one sign-out and forget the account
// once, and a sign-in after it keeps its new session: no late answer of the old session signs it out.
it("runs one sign-out for two overlapping calls, and a sign-in after it keeps its session", async () => {
  await checkAnswers(ERIKA);
  const first = outcome(current.signOut());
  const second = outcome(current.signOut());
  await settle();
  expect(server.signOuts).toHaveLength(1);
  server.signOuts[0]?.give(undefined);
  await settle();
  expect([first.error(), second.error()]).toEqual(["resolved", "resolved"]);
  expect(forgotten).toHaveBeenCalledExactlyOnceWith(ERIKA.account.userId);
  const attempt = outcome(current.signIn(credentials));
  await settle();
  server.signIns[0]?.give(MAX);
  await settle();
  expect(attempt.error()).toBe("resolved");
  expect(current.session).toEqual({ status: "signedIn", session: MAX });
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
    signingIn = outcome(current.signIn(credentials));
    signingOut = outcome(current.signOut());
    await callbacks();
  });
  expect(signingOut.error()).toBe("IllegalStateTransitionError");
  expect(server.signOuts).toHaveLength(0);
  server.signIns[0]?.give(MAX);
  await settle();
  expect(signingIn.error()).toBe("resolved");
  expect(current.session).toEqual({ status: "signedIn", session: MAX });
  expect(tabTag()).toBe(server.cookie);
});

it("gives both callers of one failed sign-out its error, and a second sign-out runs afresh", async () => {
  await checkAnswers(ERIKA);
  const first = outcome(current.signOut());
  const second = outcome(current.signOut());
  await settle();
  server.signOuts[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  expect([first.error(), second.error()]).toEqual([{ kind: "serverUnreachable" }, { kind: "serverUnreachable" }]);
  expect(current.session).toEqual({ status: "signedIn", session: ERIKA });
  const retry = outcome(current.signOut());
  await settle();
  expect(server.signOuts).toHaveLength(2);
  server.signOuts[1]?.give(undefined);
  await settle();
  expect(retry.error()).toBe("resolved");
  expect(current.session.status).toBe("signedOut");
  expect(forgotten).toHaveBeenCalledExactlyOnceWith(ERIKA.account.userId);
});

it("lets a sign-in called in the same stack as the check's answer win", async () => {
  let attempt = outcome(Promise.resolve());
  await act(async () => {
    server.checks[0]?.give(ERIKA);
    attempt = outcome(current.signIn(credentials));
    await callbacks();
  });
  expect(server.signIns).toHaveLength(1);
  server.signIns[0]?.give(MAX);
  await settle();
  expect(attempt.error()).toBe("resolved");
  expect(current.session).toEqual({ status: "signedIn", session: MAX });
  expect(tabTag()).toBe(server.cookie);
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
 * | session check | checking again by retry | as checkFailed: retry is offered only in checkFailed |
 * | sign-in | any state | unreachable: the machine leaves signingIn only by the sign-in's own answer (sessionMachine.test, "signingIn is left only by its own answer"); a sign-out and a second sign-in are refused there (above) |
 * | sign-out | signedIn of its account, or expired | not moved on: still its session, the sign-out applies ("completes a sign-out whose session ended", SessionProvider.test) |
 * | sign-out | signingIn, signedIn of another, checking, checkFailed, signedOut | unreachable: a sign-in waits while it runs (above), no check runs from signedIn or expired, and only the sign-out itself signs out |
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
      void current.signIn(credentials).catch(() => undefined);
      await callbacks();
    },
  ],
  [
    "signedIn",
    async () => {
      void current.signIn(credentials);
      await callbacks();
      server.signIns[0]?.give(MAX);
      await callbacks();
    },
  ],
  [
    "expired",
    async () => {
      void current.signIn(credentials);
      await callbacks();
      server.signIns[0]?.give(MAX);
      await callbacks();
      reportEndedSession();
    },
  ],
  [
    "signedOut",
    async () => {
      void current.signIn(credentials);
      await callbacks();
      server.signIns[0]?.give(MAX);
      await callbacks();
      void current.signOut();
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
    expect(current.session).toEqual(MOVED_TO[movedTo]);
    expect(tabTag()).toBe(movedTo === "signedIn" ? MAX.sessionTag : null);
    expect(server.checks).toHaveLength(1);
  },
);

it.each(OLD_ANSWERS)("drops a check's answer once a newer check failed: it %s", async (_answer, give) => {
  const oldCheck = server.checks[0];
  if (oldCheck === undefined) throw new Error("No check ran");
  const attempt = outcome(current.signIn(credentials));
  await settle();
  server.signIns[0]?.fail(new UiErrorException({ kind: "serverUnreachable" }));
  await settle();
  server.checks[1]?.fail(new UiErrorException({ kind: "serverTimedOut" }));
  await settle();
  const failed = current.session;
  expect(failed).toEqual({ status: "checkFailed", error: { kind: "serverTimedOut" } });
  give(oldCheck);
  await settle();
  expect(attempt.error()).toEqual({ kind: "serverUnreachable" });
  expect(current.session).toBe(failed);
});
