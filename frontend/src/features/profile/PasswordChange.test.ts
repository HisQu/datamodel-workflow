// @vitest-environment happy-dom
// Spec: #338 (F82, "Password: Change password"; PRV-174): before Save the form says what the change does to the
// other sessions and PCs; a change keeps this tab signed in; a wrong current password keeps the form open with its
// own reason and does not end the signed-in session (the web app ends it only on authentication_required); a lock
// says its minutes; no typed password stays once the form closes. Real path: the real API call and HTTP client,
// signed in to a fictional session, with only `fetch` stubbed.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listenForEndedSession, rememberSession } from "../../api/http/sessionCredentials";
import i18n from "../../i18n";
import PasswordChange from "./PasswordChange";

const fetchMock = vi.fn<typeof fetch>();
const sessionEnded = vi.fn();
let container: HTMLDivElement;
let root: Root;

function button(name: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((each) => each.textContent === name);
  if (found === undefined) throw new Error(`No button ${name}`);
  return found;
}

async function type(id: string, value: string) {
  const input = container.querySelector<HTMLInputElement>(`#${id}`);
  if (input === null) throw new Error(`No field ${id}`);
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

async function click(name: string) {
  await act(async () => {
    button(name).click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

function refusal(code: string, status: number, details: Record<string, unknown> = {}): Response {
  const problem = { type: "", title: "", status, detail: "", instance: "", code, request_id: "fictional", details };
  return new Response(JSON.stringify(problem), { status, headers: { "Content-Type": "application/problem+json" } });
}

function fieldValues(): string[] {
  return [...container.querySelectorAll("input")].map((input) => input.value);
}

async function fill(confirmation = "a different fictional passphrase") {
  await act(async () => {
    root.render(createElement(PasswordChange));
    await Promise.resolve();
  });
  await click("Change password");
  await type("own-password-current", "correct horse battery staple");
  await type("own-password-password", "a different fictional passphrase");
  await type("own-password-confirmation", confirmation);
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.stubGlobal("fetch", fetchMock);
  listenForEndedSession(sessionEnded);
  rememberSession({ csrfToken: "fictional-csrf-token", sessionTag: "fictional-session-tag" });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  listenForEndedSession(null);
  rememberSession(null);
  fetchMock.mockReset();
  sessionEnded.mockReset();
  vi.unstubAllGlobals();
});

it("says what the change does before Save, and the tab stays signed in after it", async () => {
  fetchMock.mockResolvedValue(new Response(null, { status: 204 }));

  await fill();

  expect(container.textContent).toContain(
    "You are signed out everywhere else, and your PCs can no longer run steps until you connect them again",
  );
  await click("Save");
  const [url, init] = fetchMock.mock.calls[0] ?? [];
  expect(url).toEqual(expect.stringContaining("/accounts/users/me/password"));
  expect(init?.method).toBe("PUT");
  expect(typeof init?.body === "string" ? JSON.parse(init.body) : null).toEqual({
    current_password: "correct horse battery staple",
    new_password: "a different fictional passphrase",
  });
  expect(container.querySelector("input")).toBeNull();
  expect(container.textContent).toContain("Password changed");
  expect(sessionEnded).not.toHaveBeenCalled();
});

it("keeps the form open with its own reason for a wrong current password, and the tab signed in", async () => {
  fetchMock.mockResolvedValue(refusal("invalid_credentials", 401));

  await fill();
  await click("Save");

  expect(container.querySelector("#own-password-current")).not.toBeNull();
  expect(container.textContent).toContain("The current password is not correct.");
  expect(sessionEnded).not.toHaveBeenCalled();
});

it("sends nothing while the new password and its repetition differ", async () => {
  await fill("another fictional passphrase");
  await click("Save");

  expect(fetchMock).not.toHaveBeenCalled();
  expect(container.textContent).toContain("The passwords do not match.");
});

it("ends the session when the same request is answered authentication_required, so the assertions above can fail", async () => {
  fetchMock.mockResolvedValue(refusal("authentication_required", 401));

  await fill();
  await click("Save");

  expect(sessionEnded).toHaveBeenCalledOnce();
});

it("says how many minutes sign-in's lock holds", async () => {
  fetchMock.mockResolvedValue(refusal("rate_limited", 429, { retry_after_seconds: 90 }));

  await fill();
  await click("Save");

  expect(container.textContent).toContain("Too many wrong passwords. Try again in 2 minutes.");
});

it.each(["Save", "Cancel"])("shows empty fields when it opens again after %s", async (closing) => {
  fetchMock.mockResolvedValue(new Response(null, { status: 204 }));

  await fill();
  await click(closing);
  await click("Change password");

  expect(fieldValues()).toEqual(["", "", ""]);
});
