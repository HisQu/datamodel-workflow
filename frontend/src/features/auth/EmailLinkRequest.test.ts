// @vitest-environment happy-dom
// Spec: #335: an account page whose link is missing or does not work sends a new one from where
// the person is. The server answers alike for every address (Q-36, accounts.md "Sign-up and
// mail"), so the page never says whether an address has an account; where it sends no mail, the
// page says that no link can be sent and offers nothing to press.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readRegistrationStatus, requestEmailVerification, requestPasswordReset } from "../../api/accountsApi";
import type * as AccountsApi from "../../api/accountsApi";
import { UiErrorException } from "../../errors/uiError";
import i18n from "../../i18n";
import EmailLinkRequest, { type EmailLinkPurpose } from "./EmailLinkRequest";

vi.mock("../../api/accountsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof AccountsApi>()),
  readRegistrationStatus: vi.fn(),
  requestEmailVerification: vi.fn(() => Promise.resolve()),
  requestPasswordReset: vi.fn(() => Promise.resolve()),
}));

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

async function show(purpose: EmailLinkPurpose, email?: string) {
  act(() => {
    root.render(createElement(EmailLinkRequest, { purpose, email }));
  });
  await settle();
}

const buttons = () => [...container.querySelectorAll("button")];

async function press(name: string) {
  const button = buttons().find((each) => each.textContent === name);
  if (button === undefined) throw new Error(`No button ${name}`);
  act(() => {
    button.click();
  });
  await settle();
}

function typeAddress(address: string) {
  const input = container.querySelector<HTMLInputElement>("#email-link-address");
  if (input === null) throw new Error("No address field");
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, address);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

async function sendTyped(address: string) {
  typeAddress(address);
  act(() => {
    container.querySelector("form")?.requestSubmit();
  });
  await settle();
}

it("sends a new link to the address the page knows, with one button", async () => {
  await show("verification", "tessa@example.org");
  expect(container.querySelector("input")).toBeNull();
  await press(i18n.t("emailLink.resend"));
  expect(requestEmailVerification).toHaveBeenCalledWith("tessa@example.org");
  expect(container.textContent).toContain(i18n.t("emailLink.sent"));
});

it.each([
  { purpose: "verification" as const, sent: requestEmailVerification, notSent: requestPasswordReset },
  { purpose: "passwordReset" as const, sent: requestPasswordReset, notSent: requestEmailVerification },
])(
  "asks for the address where the page knows none, and sends a $purpose link to it",
  async ({ purpose, sent, notSent }) => {
    await show(purpose);
    await sendTyped("tessa@example.org");
    expect(sent).toHaveBeenCalledWith("tessa@example.org");
    expect(notSent).not.toHaveBeenCalled();
  },
);

it("answers every address with the same words, naming none of them", async () => {
  const answers: string[] = [];
  for (const address of ["has-an-account@example.org", "has-none@example.org"]) {
    await show("passwordReset");
    await sendTyped(address);
    const answer = [...container.querySelectorAll(".app-status")].map((each) => each.textContent).join(" ");
    expect(answer).not.toContain(address);
    answers.push(answer);
    act(() => {
      root.unmount();
    });
    root = createRoot(container);
  }
  expect(answers[0]).toBe(i18n.t("emailLink.sent"));
  expect(answers[1]).toBe(answers[0]);
});

it("says that no link can be sent, and offers nothing, where the server sends no mail", async () => {
  vi.mocked(readRegistrationStatus).mockResolvedValue({
    selfRegistration: "with_approval",
    emailDelivery: false,
    closedBecause: null,
  });
  await show("verification", "tessa@example.org");
  expect(container.textContent).toBe(i18n.t("emailLink.noDelivery"));
  expect(buttons()).toEqual([]);
  expect(container.querySelector("input")).toBeNull();
});

it("shows why a request was refused instead of saying a link is on its way", async () => {
  vi.mocked(requestEmailVerification).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  await show("verification", "tessa@example.org");
  await press(i18n.t("emailLink.resend"));
  expect(container.textContent).not.toContain(i18n.t("emailLink.sent"));
  expect(container.textContent).toContain(i18n.t("errors.serverUnreachable.title"));
});

// Review S6: the answer belongs to the address it was asked for, not to one typed afterwards.
it("shows no answer for an address typed after the request, whether before or after it answered", async () => {
  await show("passwordReset");
  await sendTyped("tessa@example.org");
  typeAddress("other@example.org");
  expect(container.textContent).not.toContain(i18n.t("emailLink.sent"));

  let answer: () => void = () => undefined;
  vi.mocked(requestPasswordReset).mockReturnValueOnce(
    new Promise<void>((resolve) => {
      answer = resolve;
    }),
  );
  await sendTyped("other@example.org");
  typeAddress("third@example.org");
  await act(async () => {
    answer();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(container.textContent).not.toContain(i18n.t("emailLink.sent"));
});
