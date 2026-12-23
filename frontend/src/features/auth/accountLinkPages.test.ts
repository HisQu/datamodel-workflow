// @vitest-environment happy-dom
// Spec: #335: every account page that says a link is missing or does not work offers a new one
// from that page, and where the server sends no mail (Q-36: an administrator then approves new
// accounts) the register and forgot pages say only what is true.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, type RouteObject } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  confirmEmailVerification,
  confirmPasswordReset,
  readRegistrationStatus,
  requestEmailVerification,
  requestPasswordReset,
} from "../../api/accountsApi";
import type * as AccountsApi from "../../api/accountsApi";
import { UiErrorException } from "../../errors/uiError";
import i18n from "../../i18n";
import { SessionContext, type SessionContextValue } from "../../session/sessionContext";
import ForgotPasswordPage from "./ForgotPasswordPage";
import LoginForm from "./LoginForm";
import RegisterPage from "./RegisterPage";
import ResetPasswordPage from "./ResetPasswordPage";
import VerifyEmailPage from "./VerifyEmailPage";
import WaitingForApprovalPage from "./WaitingForApprovalPage";

vi.mock("../../api/accountsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof AccountsApi>()),
  readFirstAdministratorSetupOpen: () => Promise.resolve(false),
  readRegistrationStatus: vi.fn(),
  register: vi.fn(() => Promise.resolve()),
  confirmEmailVerification: vi.fn(),
  confirmPasswordReset: vi.fn(),
  requestEmailVerification: vi.fn(() => Promise.resolve()),
  requestPasswordReset: vi.fn(() => Promise.resolve()),
}));
vi.mock("../../ui/controls/LanguageThemeControls", () => ({ default: () => null }));

/** The server's refusal of `code`, as the HTTP client throws it. */
const refusal = (code: string, details: Record<string, string> = {}) =>
  new UiErrorException({
    kind: "problem",
    problem: {
      type: `urn:dmw:error:${code}`,
      title: "",
      status: 400,
      detail: "",
      instance: "",
      code,
      requestId: "",
      details,
    },
  });

/** A sign-in the server refuses because the account waits for a confirmed address. */
const pendingSession: SessionContextValue = {
  session: { status: "signedOut" },
  signIn: () => Promise.reject(refusal("account_pending", { waits_for: "confirm_email" })),
  signOut: () => Promise.resolve(),
  retrySessionCheck: () => undefined,
  accountRenamed: () => undefined,
};

const ROUTES: RouteObject[] = [
  { path: "/login", element: createElement(LoginForm) },
  { path: "/waiting-for-approval", element: createElement(WaitingForApprovalPage) },
  { path: "/verify", element: createElement(VerifyEmailPage) },
  { path: "/reset", element: createElement(ResetPasswordPage) },
  { path: "/forgot", element: createElement(ForgotPasswordPage) },
  { path: "/register", element: createElement(RegisterPage) },
];

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(readRegistrationStatus).mockResolvedValue({
    selfRegistration: "with_approval",
    emailDelivery: true,
    closedBecause: null,
  });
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
  vi.clearAllMocks();
});

const settle = () =>
  act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });

async function open(path: string) {
  const router = createMemoryRouter(ROUTES, { initialEntries: [path] });
  act(() => {
    root.render(
      createElement(SessionContext.Provider, { value: pendingSession }, createElement(RouterProvider, { router })),
    );
  });
  await settle();
}

function type(selector: string, value: string) {
  const input = container.querySelector<HTMLInputElement>(selector);
  if (input === null) throw new Error(`No field ${selector}`);
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

async function submit(form: Element | null | undefined) {
  if (!(form instanceof HTMLFormElement)) throw new Error("No form");
  act(() => {
    form.requestSubmit();
  });
  await settle();
}

async function press(name: string) {
  const button = [...container.querySelectorAll("button")].find((each) => each.textContent === name);
  if (button === undefined) throw new Error(`No button ${name}`);
  act(() => {
    button.click();
  });
  await settle();
}

const passwordFields = () => container.querySelectorAll("input[type='password']");

it.each([
  {
    case: "the server refused",
    path: "/verify?token=fictional-used-token",
    says: "errors.problem.email_link_invalid.title",
  },
  { case: "has no token", path: "/verify", says: "verify.noToken" },
])("offers one new verification link where the link $case", async ({ path, says }) => {
  vi.mocked(confirmEmailVerification).mockRejectedValue(refusal("email_link_invalid"));
  await open(path);
  expect(container.textContent).toContain(i18n.t(says));
  type("#email-link-address", "tessa@example.org");
  await submit(container.querySelector("#email-link-address")?.closest("form"));
  expect(requestEmailVerification).toHaveBeenCalledTimes(1);
  expect(requestEmailVerification).toHaveBeenCalledWith("tessa@example.org");
});

// Spec: PRV-179, L-2: a reset ends every session and unpairs every PC, and its page says so,
// in the words the password change uses, for as long as the person needs to read it. It
// promises no sign-out from other apps (ADR-0024): their sign-ins may end later.
const RESET_ENDED_EN = [
  "You are signed out of DMW everywhere, and your PCs can no longer run steps",
  "until you connect them again on the Connect this PC page.",
];
const RESET_ENDED_DE = [
  "Sie sind überall von DMW abgemeldet, und Ihre PCs können keine Schritte",
  "bis Sie sie auf der Seite Diesen PC verbinden neu verbinden.",
];
it.each([
  ["en", "New password", "Repeat the new password", RESET_ENDED_EN, "Sign in now"],
  ["de", "Neues Passwort", "Neues Passwort wiederholen", RESET_ENDED_DE, "Jetzt anmelden"],
])("says in %s what a reset has ended until the person signs in", async (language, password, repeat, ended, signIn) => {
  vi.mocked(confirmPasswordReset).mockResolvedValue(undefined);
  await i18n.changeLanguage(language);
  await open("/reset?token=fictional-reset-token");
  type(`input[aria-label='${password}']`, "fictional-password-1234");
  type(`input[aria-label='${repeat}']`, "fictional-password-1234");
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"], shouldAdvanceTime: true });
  try {
    await submit(container.querySelector("form"));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000);
    });
  } finally {
    vi.useRealTimers();
  }
  for (const words of ended) expect(container.textContent).toContain(words);
  await press(signIn);
  expect(passwordFields()).toHaveLength(1);
});

it("replaces a refused reset link's password fields with a way to a new reset link", async () => {
  vi.mocked(confirmPasswordReset).mockRejectedValue(refusal("email_link_invalid"));
  await open("/reset?token=fictional-expired-token");
  type("input[aria-label='New password']", "fictional-password-1234");
  type("input[aria-label='Repeat the new password']", "fictional-password-1234");
  await submit(container.querySelector("form"));
  expect(passwordFields()).toHaveLength(0);
  type("#email-link-address", "tessa@example.org");
  await submit(container.querySelector("form"));
  expect(requestPasswordReset).toHaveBeenCalledWith("tessa@example.org");
});

it("offers no reset form where the server sends no mail", async () => {
  vi.mocked(readRegistrationStatus).mockResolvedValue({
    selfRegistration: "with_approval",
    emailDelivery: false,
    closedBecause: null,
  });
  await open("/forgot");
  expect(container.querySelector("form")).toBeNull();
  expect(container.textContent).toContain(i18n.t("emailLink.noDelivery"));
  expect(container.textContent).not.toContain(i18n.t("emailLink.sent"));
});

it("says, without mail, that an administrator approves a registration, and nothing of a link", async () => {
  vi.mocked(readRegistrationStatus).mockResolvedValue({
    selfRegistration: "with_approval",
    emailDelivery: false,
    closedBecause: null,
  });
  await open("/register");
  expect(container.textContent).toContain(i18n.t("register.introApproval"));
  type("#register-email", "tessa@example.org");
  type("#register-name", "Tessa Example");
  for (const field of passwordFields()) {
    type(`#${field.id}`, "fictional-password-1234");
  }
  await submit(container.querySelector("form"));
  expect(container.textContent).toContain(i18n.t("register.requestedMessage", { email: "tessa@example.org" }));
  expect(container.textContent.toLowerCase()).not.toContain("link");
  expect(container.querySelectorAll("button")).toHaveLength(0);
});

it("sends a new confirmation link from the waiting page to the address typed at sign-in", async () => {
  await open("/login");
  type("input[type='email']", "tessa@example.org");
  type("input[type='password']", "fictional-password-1234");
  await submit(container.querySelector("form"));
  expect(container.textContent).toContain(i18n.t("waitingApproval.waitsFor.confirm_email"));
  await press(i18n.t("emailLink.resend"));
  expect(requestEmailVerification).toHaveBeenCalledWith("tessa@example.org");
});

it("asks for the address and sends a new confirmation link where the waiting page is opened directly", async () => {
  await open("/waiting-for-approval");
  type("#email-link-address", "tessa@example.org");
  await submit(container.querySelector("#email-link-address")?.closest("form"));
  expect(requestEmailVerification).toHaveBeenCalledWith("tessa@example.org");
});
