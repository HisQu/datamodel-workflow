// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { allowing } from "../api/access/decisionFixtures";
import type { BrowserSession } from "../api/accountsApi";
import { reportEndedSession } from "../api/http/sessionCredentials";
import SessionProvider from "./SessionProvider";
import { useSession, type SessionContextValue } from "./sessionContext";
import { onSignOut } from "./signOutCleanups";

const SESSION: BrowserSession = {
  account: { userId: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a", email: "erika@example.org", displayName: "Erika Beispiel", accountRole: "member" },
  csrfToken: "fictional-csrf-token",
  expiresAt: "2026-12-01T10:00:00Z",
  decisions: allowing([]),
};

const OTHER_SESSION: BrowserSession = {
  ...SESSION,
  account: { userId: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b", email: "max@example.org", displayName: "Max Muster", accountRole: "member" },
  csrfToken: "fictional-other-csrf-token",
};

const server = vi.hoisted(() => ({ endSession: (): Promise<void> => Promise.resolve() }));
vi.mock("../api/accountsApi", () => ({
  readCurrentSession: () => Promise.resolve(SESSION),
  startSession: () => Promise.resolve(OTHER_SESSION),
  endCurrentSession: () => server.endSession(),
}));

const forgotten = vi.fn<(userId: string) => void>();
onSignOut(forgotten);

let container: HTMLDivElement;
let root: Root;
let current: SessionContextValue;

function Probe({ seen }: { seen: (value: SessionContextValue) => void }) {
  seen(useSession());
  return null;
}

beforeEach(async () => {
  container = document.createElement("div");
  root = createRoot(container);
  await act(async () => {
    root.render(createElement(SessionProvider, null, createElement(Probe, { seen: (value) => { current = value; } })));
    await Promise.resolve();
  });
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  forgotten.mockReset();
});

// Spec: Sol r1 S2 (session isolation, 30 Nov): the server ends the session for a sign-out, and another request's refusal
// reaches the tab before the sign-out's own answer, which the HTTP client then drops with the ended session. Signing out
// still completes: the account's browser-kept state is forgotten and the tab is signed out.
it("completes a sign-out whose session ended before its answer arrived", async () => {
  expect(current.session.status).toBe("signedIn");
  server.endSession = async () => {
    act(() => {
      reportEndedSession();
    });
    await Promise.resolve();
    throw new DOMException("The session that sent this request has ended.", "AbortError");
  };
  await act(async () => {
    await current.signOut();
  });
  expect(forgotten).toHaveBeenCalledExactlyOnceWith(SESSION.account.userId);
  expect(current.session.status).toBe("signedOut");
});

// Spec: Sol r2 N2: the session ends while signing out, and the person signs in again in this tab, as someone else, before the
// sign-out's answer arrives. The late sign-out forgets its own account only: the new session stays, and the caller is told.
it("leaves a sign-in that overtook a pending sign-out signed in", async () => {
  let answerSignOut: (error: DOMException) => void = () => undefined;
  server.endSession = () => new Promise<void>((_resolve, reject) => { answerSignOut = reject; });
  let outcome: Promise<unknown> = Promise.resolve(null);
  act(() => {
    outcome = current.signOut().then(() => "signedOut", (error: unknown) => error);
  });
  act(() => {
    reportEndedSession();
  });
  expect(current.session.status).toBe("expired");
  await act(async () => {
    await current.signIn({ email: "max@example.org", password: "fictional-password" });
  });
  await act(async () => {
    answerSignOut(new DOMException("The session that sent this request has ended.", "AbortError"));
    await outcome;
  });
  expect(await outcome).toBeInstanceOf(DOMException);
  expect(forgotten).toHaveBeenCalledExactlyOnceWith(SESSION.account.userId);
  expect(current.session).toEqual({ status: "signedIn", session: OTHER_SESSION });
});
