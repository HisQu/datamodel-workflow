// @vitest-environment happy-dom
// Spec: #339 (the session owner guards a second sign-in; design note accepted 21 Dec). The real provider and machine,
// with the account API's answers held until the test gives them. The browser's cookie is the session of the last
// answered sign-in (the server sets it unconditionally, accounts.md Transports); the tab's session is the tag its
// requests name. No sign-in may leave the two belonging to different people.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { allowing } from "../api/access/decisionFixtures";
import type { BrowserSession } from "../api/accountsApi";
import { SESSION_TAG_HEADER, sessionHeadersForRequest } from "../api/http/sessionCredentials";
import { UiErrorException, type UiError } from "../errors/uiError";
import SessionProvider from "./SessionProvider";
import { useSession, type SessionContextValue } from "./sessionContext";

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

let root: Root;
let current: SessionContextValue;
function Probe({ seen }: { seen: (value: SessionContextValue) => void }) {
  seen(useSession());
  return null;
}
const keep = (value: SessionContextValue) => {
  current = value;
};
const tabTag = () => sessionHeadersForRequest("GET").find(([name]) => name === SESSION_TAG_HEADER)?.[1] ?? null;
const settle = () => act(() => new Promise<void>((resolve) => setTimeout(resolve, 0)));
const credentials = { email: "fictional@example.org", password: "fictional-password" };

/** The outcome of a call, kept so a refusal can be read after the fact. */
function outcome(call: Promise<void>): { readonly error: () => UiError | "none" | "other" } {
  let seen: UiError | "none" | "other" = "none";
  call.catch((caught: unknown) => {
    seen = caught instanceof UiErrorException ? caught.uiError : "other";
  });
  return { error: () => seen };
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  server.checks = [];
  server.signIns = [];
  server.signOuts = [];
  server.cookie = null;
  root = createRoot(document.createElement("div"));
  await act(async () => {
    root.render(createElement(SessionProvider, null, createElement(Probe, { seen: keep })));
    await Promise.resolve();
  });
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
  expect(first.error()).toBe("none");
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
  expect(attempt.error()).toBe("none");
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
  expect(attempt.error()).toBe("none");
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
  expect(signingOut.error()).toBe("other");
  expect(server.signOuts).toHaveLength(0);
  expect(current.session.status).toBe("signingIn");
});
