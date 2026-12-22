import { act, createElement, StrictMode, type ComponentType, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, vi } from "vitest";
import { allowing } from "../api/access/decisionFixtures";
import type { BrowserSession } from "../api/accountsApi";
import { SESSION_TAG_HEADER, sessionHeadersForRequest } from "../api/http/sessionCredentials";
import { UiErrorException, type UiError } from "../errors/uiError";
import { useSession, type SessionContextValue } from "./sessionContext";
import { onSignOut } from "./signOutCleanups";

/**
 * The real session provider and machine, with the account API's answers held until the test gives them (#339). The
 * browser's cookie is the session of the last answered sign-in (the server sets it unconditionally, accounts.md
 * Transports); the tab's session is the tag its requests name. A test file mocks the account API with
 * `ACCOUNTS_API_DOUBLE` and calls `withSessionProvider` with the real provider; this file imports no app module that
 * reads the account API, so the mock can import it.
 */
const sessionOf = (name: string): BrowserSession => ({
  account: { userId: `fictional-${name}`, email: `${name}@example.org`, displayName: name, accountRole: "member" },
  csrfToken: `fictional-csrf-${name}`,
  sessionTag: `fictional-tag-${name}`,
  expiresAt: "2026-12-31T10:00:00Z",
  decisions: allowing([]),
  listsEveryProject: false,
});
export const ERIKA = sessionOf("erika");
export const MAX = sessionOf("max");
export const credentials = { email: "fictional@example.org", password: "fictional-password" };

/** An answer the test gives when it chooses. */
export interface Held<T> {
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

/** What the provider sent, in order, each answer held; and the cookie. */
export const server = {
  checks: [] as Held<unknown>[],
  signIns: [] as Held<unknown>[],
  signOuts: [] as Held<undefined>[],
  cookie: null as string | null,
};
export const ACCOUNTS_API_DOUBLE = {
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
};

/** The account a sign-out forgot. */
export const forgotten = vi.fn<(userId: string) => void>();
onSignOut(forgotten);

/** The provider's value at its last render, and the session states it rendered, in order. */
let lastRendered: SessionContextValue | null = null;
export const tab = {
  get current(): SessionContextValue {
    if (lastRendered === null) throw new Error("The provider has not rendered yet.");
    return lastRendered;
  },
  rendered: [] as string[],
};
function Probe({ seen }: { seen: (value: SessionContextValue) => void }) {
  seen(useSession());
  return null;
}
const keep = (value: SessionContextValue) => {
  lastRendered = value;
  tab.rendered.push(value.session.status);
};
export const tabTag = () => sessionHeadersForRequest("GET").find(([name]) => name === SESSION_TAG_HEADER)?.[1] ?? null;
/** Lets pending promise callbacks run, with no render in between when called inside one `act`. */
export async function callbacks() {
  for (let step = 0; step < 6; step += 1) await Promise.resolve();
}
/** Lets every answer given so far take effect, renders and effects included. */
export const settle = () => act(callbacks);

/** How a call ended so far: `"pending"`, `"resolved"`, its typed error, or the name of any other error. */
type Outcome = string | UiError;
export function outcome(call: Promise<void>): { readonly error: () => Outcome } {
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

export async function checkAnswers(found: BrowserSession | null) {
  server.checks.at(-1)?.give(found);
  await settle();
}

let root: Root;
let provider: ComponentType<{ children: ReactNode }>;

export async function mount(strict: boolean) {
  root = createRoot(document.createElement("div"));
  const tree = createElement(provider, null, createElement(Probe, { seen: keep }));
  await act(async () => {
    root.render(strict ? createElement(StrictMode, null, tree) : tree);
    await Promise.resolve();
  });
}

export function unmount() {
  act(() => {
    root.unmount();
  });
}

/** A fresh provider before each test, its check sent and unanswered; unmounted after. */
export function withSessionProvider(sessionProvider: ComponentType<{ children: ReactNode }>) {
  provider = sessionProvider;
  beforeEach(async () => {
    Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
    Object.assign(server, { checks: [], signIns: [], signOuts: [], cookie: null });
    tab.rendered = [];
    forgotten.mockReset();
    await mount(false);
  });
  afterEach(unmount);
}
