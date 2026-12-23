// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { allowing } from "../api/access/decisionFixtures";
import type { BrowserSession } from "../api/accountsApi";
import { browserApiUrl } from "../api/http/apiConfiguration";
import { reportEndedSession } from "../api/http/sessionCredentials";
import SessionProvider from "./SessionProvider";
import { useSession, type SessionContextValue } from "./sessionContext";
import { onSignOut } from "./signOutCleanups";

const SESSION: BrowserSession = {
  account: {
    userId: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a",
    email: "erika@example.org",
    displayName: "Erika Beispiel",
    accountRole: "member",
  },
  csrfToken: "fictional-csrf-token",
  sessionTag: "fictional-session-tag",
  expiresAt: "2026-12-01T10:00:00Z",
  decisions: allowing([]),
  listsEveryProject: false,
};

const OTHER_SESSION: BrowserSession = {
  ...SESSION,
  account: {
    userId: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b",
    email: "max@example.org",
    displayName: "Max Muster",
    accountRole: "member",
  },
  csrfToken: "fictional-other-csrf-token",
  sessionTag: "fictional-other-session-tag",
};

const server = vi.hoisted(() => ({ endSession: (): Promise<void> => Promise.resolve() }));
const startSession = vi.hoisted(() => vi.fn<() => Promise<BrowserSession>>());
const readCurrentSession = vi.hoisted(() =>
  vi.fn<(signal?: AbortSignal, handedOn?: string | null) => Promise<BrowserSession | null>>(),
);
vi.mock("../api/accountsApi", () => ({
  readCurrentSession,
  startSession,
  endCurrentSession: () => server.endSession(),
}));

const forgotten = vi.fn<(userId: string) => void>();
onSignOut(forgotten);

let container: HTMLDivElement;
let root: Root;
let current: SessionContextValue;
/** What each render saw: the session's state, and the address a view builds in it. */
let renders: { status: string; address: string }[] = [];

function Probe({ seen }: { seen: (value: SessionContextValue) => void }) {
  const value = useSession();
  seen(value);
  renders.push({ status: value.session.status, address: browserApiUrl("/accounts/users/fiktiv/avatar/picture") });
  return null;
}

beforeEach(async () => {
  renders = [];
  startSession.mockResolvedValue(OTHER_SESSION);
  readCurrentSession.mockResolvedValue(SESSION);
  container = document.createElement("div");
  root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(
        SessionProvider,
        null,
        createElement(Probe, {
          seen: (value) => {
            current = value;
          },
        }),
      ),
    );
    await Promise.resolve();
  });
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  forgotten.mockReset();
  startSession.mockReset();
  readCurrentSession.mockReset();
  window.history.replaceState(null, "", "/");
});

// Spec: Sol review of the browser-session table (P2): a page an issued IRI handed on to names the entry's session in its
// session check, so the server refuses a session another tab signed in meanwhile instead of the page taking it over. The
// address then forgets it, so a reload checks the browser's own session.
it("names the session an entry handed the page on to in its check, then drops it from the address", async () => {
  act(() => {
    root.unmount();
  });
  window.history.replaceState(null, "", "/threads/fiktiv?beside=ontology&dmw_session=handed-on-tag");
  readCurrentSession.mockReset();
  readCurrentSession.mockResolvedValue(null);
  root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(
        SessionProvider,
        null,
        createElement(Probe, {
          seen: (value) => {
            current = value;
          },
        }),
      ),
    );
    await Promise.resolve();
  });
  expect(readCurrentSession).toHaveBeenCalledExactlyOnceWith(expect.any(AbortSignal), "handed-on-tag");
  expect(window.location.search).toBe("?beside=ontology");
  expect(current.session.status).toBe("signedOut");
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

// Spec: Sol re-check 3 P2 (session isolation, 30 Nov): the sign-out's request is sent, the session ends meanwhile, and the person
// signs in again in this tab before the sign-out is answered. The sign-in starts only once the sign-out's answer arrived, so
// that late answer can't clear the new session's cookie or sign the new session out.
it("starts a sign-in only after a pending sign-out was answered, and keeps the new session", async () => {
  let answerSignOut: () => void = () => undefined;
  server.endSession = () =>
    new Promise<void>((resolve) => {
      answerSignOut = resolve;
    });
  let signedOut: Promise<void> = Promise.resolve();
  act(() => {
    signedOut = current.signOut();
  });
  act(() => {
    reportEndedSession();
  });
  expect(current.session.status).toBe("expired");
  let signedIn: Promise<void> = Promise.resolve();
  await act(async () => {
    signedIn = current.signIn({ email: "max@example.org", password: "fictional-password" });
    await Promise.resolve();
  });
  expect(startSession).not.toHaveBeenCalled();
  await act(async () => {
    answerSignOut();
    await signedOut;
    await signedIn;
  });
  expect(startSession).toHaveBeenCalledOnce();
  expect(forgotten).toHaveBeenCalledExactlyOnceWith(SESSION.account.userId);
  expect(current.session).toEqual({ status: "signedIn", session: OTHER_SESSION });
});

// Spec: Sol re-check 4 P1 (session isolation, 30 Nov): the HTTP client knows the session before any view renders in it, so
// an address a view builds in its first signed-in render (a picture, a download) already names the session, after the
// session check and after a sign-in.
it("names the session in the addresses of the first signed-in render", async () => {
  const signedIn = renders.filter((render) => render.status === "signedIn");
  expect(signedIn[0]?.address).toBe(`/api/accounts/users/fiktiv/avatar/picture?dmw_session=${SESSION.sessionTag}`);
  act(() => {
    reportEndedSession();
  });
  renders = [];
  await act(async () => {
    await current.signIn({ email: "max@example.org", password: "fictional-password" });
  });
  expect(renders.find((render) => render.status === "signedIn")?.address).toBe(
    `/api/accounts/users/fiktiv/avatar/picture?dmw_session=${OTHER_SESSION.sessionTag}`,
  );
});

// Spec: Sol re-check 4 P1: a request of the signed-in tab that the server refused for naming no session means the tab is
// out of step with its own session: the page loads again, rather than signing the person out.
it("loads the page again when the server says a request named no session", () => {
  window.sessionStorage.clear();
  const reload = vi.spyOn(window.location, "reload").mockImplementation(() => undefined);
  act(() => {
    reportEndedSession("untagged");
  });
  expect(reload).toHaveBeenCalledOnce();
  expect(current.session.status).toBe("signedIn");
  reload.mockRestore();
});

// Spec: Sol re-check 5 P2: the page loads again by itself at most once a minute across loads; when the page that loaded
// is out of step again, the person signs in again instead of the page loading for ever.
it("asks to sign in again when the page already loaded again for this a moment ago", () => {
  window.sessionStorage.clear();
  const reload = vi.spyOn(window.location, "reload").mockImplementation(() => undefined);
  act(() => {
    reportEndedSession("untagged");
  });
  act(() => {
    reportEndedSession("untagged");
  });
  expect(reload).toHaveBeenCalledOnce();
  expect(current.session.status).toBe("expired");
  reload.mockRestore();
});
