// @vitest-environment happy-dom
import { act, createElement, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi, type MockInstance } from "vitest";
import { allowing } from "../../api/access/decisionFixtures";
import { readRegistrationStatus, type BrowserSession } from "../../api/accountsApi";
import { rememberSession } from "../../api/http/sessionCredentials";
import i18n from "../../i18n";
import { SessionContext, type SessionContextValue } from "../../session/sessionContext";
import type { SessionState } from "../../session/sessionMachine";
import LoginForm from "./LoginForm";

vi.mock("../../api/accountsApi", () => ({
  readFirstAdministratorSetupOpen: () => Promise.resolve(false),
  readRegistrationStatus: vi.fn(() => Promise.resolve({ selfRegistration: "off", closedBecause: null })),
}));
vi.mock("../../ui/controls/LanguageThemeControls", () => ({ default: () => null }));

const BRIDGE = "/api/accounts/companion/login?login_challenge=fictional-challenge";
const ENTRY = `/login?companion_login=${encodeURIComponent(BRIDGE)}`;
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

const signedOut = vi.fn<() => void>();
let container: HTMLDivElement;
let root: Root;
let assign: MockInstance<Location["assign"]>;

/** The sign-in page under a session that signs in as `SESSION` and signs out as asked. */
function Page({ initial }: { initial: SessionState }) {
  const [session, setSession] = useState<SessionState>(initial);
  const value: SessionContextValue = {
    session,
    signIn: () => {
      rememberSession(SESSION);
      setSession({ status: "signedIn", session: SESSION });
      return Promise.resolve();
    },
    signOut: () => {
      signedOut();
      rememberSession(null);
      setSession({ status: "signedOut" });
      return Promise.resolve();
    },
    retrySessionCheck: () => undefined,
    accountRenamed: () => undefined,
  };
  return createElement(
    SessionContext.Provider,
    { value },
    createElement(MemoryRouter, { initialEntries: [ENTRY] }, createElement(LoginForm)),
  );
}

async function open(initial: SessionState) {
  await act(async () => {
    root.render(createElement(Page, { initial }));
    await Promise.resolve();
  });
}

function button(name: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((each) => each.textContent === name);
  if (found === undefined) throw new Error(`No button ${name}`);
  return found;
}

function typeInto(input: HTMLInputElement | undefined, value: string) {
  if (input === undefined) throw new Error("No such field");
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, value);
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  assign = vi.spyOn(window.location, "assign").mockImplementation(() => undefined);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  assign.mockRestore();
  signedOut.mockReset();
  rememberSession(null);
});

// Spec: Sol re-check 5 P1 (session isolation, 30 Nov): a companion app's sign-in or an issued IRI that reaches the sign-in
// page names no tab. The session the page found is the shared cookie's, which another tab may have signed in since, so the
// page asks the person before it goes on as that account, and goes on, naming its session, only when they confirm.
it("asks before it continues as the account it found", async () => {
  rememberSession(SESSION);
  await open({ status: "signedIn", session: SESSION });
  expect(container.querySelector("h1")?.textContent).toBe("Continue as Erika Beispiel?");
  expect(container.textContent).toContain("erika@example.org");
  expect(assign).not.toHaveBeenCalled();

  await act(async () => {
    button("Continue").click();
    await Promise.resolve();
  });
  expect(assign).toHaveBeenCalledExactlyOnceWith(`${BRIDGE}&dmw_session=${SESSION.sessionTag}`);
});

it("signs the found account out when the person wants another, and goes on with none", async () => {
  rememberSession(SESSION);
  await open({ status: "signedIn", session: SESSION });
  await act(async () => {
    button("Use another account").click();
    await Promise.resolve();
  });
  expect(signedOut).toHaveBeenCalledOnce();
  expect(container.querySelector("h1")?.textContent).toBe("Sign in");
  expect(assign).not.toHaveBeenCalled();
});

// Spec: Sol re-check 5 P1: an account the person signed in with on this page is the one they chose: the page goes on at
// once, naming its session.
it("continues at once after the person signed in on this page", async () => {
  await open({ status: "signedOut" });
  const [email, password] = [...container.querySelectorAll("input")];
  await act(async () => {
    typeInto(email, SESSION.account.email);
    typeInto(password, "fictional-password");
    await Promise.resolve();
  });
  await act(async () => {
    container.querySelector("form")?.requestSubmit();
    await Promise.resolve();
  });
  expect(assign).toHaveBeenCalledExactlyOnceWith(`${BRIDGE}&dmw_session=${SESSION.sessionTag}`);
  expect(container.textContent).not.toContain("Continue as");
});

// Spec: IM-PROJECTS (a control that cannot work where it stands is not offered) and accounts.md SU-1: at
// the account limit neither a new account nor accepting an invitation is offered, and the page says why;
// low disk leaves the invitation.
it.each([
  { closedBecause: "account_limit", invitation: false },
  { closedBecause: "storage_low", invitation: true },
] as const)("offers what can work while sign-up is closed: $closedBecause", async ({ closedBecause, invitation }) => {
  vi.mocked(readRegistrationStatus).mockResolvedValueOnce({
    selfRegistration: "open",
    emailDelivery: true,
    closedBecause,
  });
  await open({ status: "signedOut" });
  const links = [...container.querySelectorAll("a")].map((link) => link.textContent);
  expect(links.includes(i18n.t("login.acceptInvitation"))).toBe(invitation);
  expect(links).not.toContain(i18n.t("login.register"));
  expect(container.textContent).toContain(i18n.t(`register.closedBecause.${closedBecause}`));
});
