// @vitest-environment happy-dom
// Spec: #338 (F82, "Name: edit in place"): the Account page renames one's own account where the name is shown. The
// session then shows the name the server kept, not what was typed; a name the server refuses leaves the field open
// with the reason, and the session as it was.
import { act, createElement, useReducer } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { renameOwnAccount, type BrowserSession, type SignedInAccount } from "../../api/accountsApi";
import type * as AccountsApi from "../../api/accountsApi";
import { UiErrorException } from "../../errors/uiError";
import i18n from "../../i18n";
import { SessionContext, type SessionContextValue } from "../../session/sessionContext";
import { transitionSession } from "../../session/sessionMachine";
import DisplayNameEdit from "./DisplayNameEdit";

vi.mock("../../api/accountsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof AccountsApi>()),
  renameOwnAccount: vi.fn(),
}));

const ACCOUNT: SignedInAccount = {
  userId: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a",
  email: "erika@example.org",
  displayName: "Erika Beispiel",
  accountRole: "member",
};
let container: HTMLDivElement;
let root: Root;

/** The Account page's row: the field shows the signed-in account, kept by the real session machine. */
function SignedInRow() {
  const signedIn = { status: "signedIn", session: { account: ACCOUNT } as BrowserSession } as const;
  const [session, apply] = useReducer(transitionSession, signedIn);
  const value = {
    accountRenamed: (userId: string, displayName: string) => {
      apply({ type: "accountRenamed", userId, displayName });
    },
  } as unknown as SessionContextValue;
  const account = session.status === "signedIn" ? session.session.account : ACCOUNT;
  return createElement(SessionContext.Provider, { value }, createElement(DisplayNameEdit, { account }));
}

async function renameTo(typed: string) {
  await act(async () => {
    root.render(createElement(SignedInRow));
    await Promise.resolve();
  });
  await act(async () => {
    button("Rename").click();
    await Promise.resolve();
  });
  const input = container.querySelector("input");
  if (input === null) throw new Error("No name field");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, typed);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await act(async () => {
    button("Save").click();
    await Promise.resolve();
  });
}

function button(name: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((each) => each.textContent === name);
  if (found === undefined) throw new Error(`No button ${name}`);
  return found;
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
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
  vi.mocked(renameOwnAccount).mockReset();
});

it("renames the account and the session shows the name the server kept", async () => {
  // The server's answer differs from what was typed, so only showing that answer passes.
  vi.mocked(renameOwnAccount).mockResolvedValue({ ...ACCOUNT, displayName: "Erika Kept" });

  await renameTo("  Erika Neu ");

  expect(renameOwnAccount).toHaveBeenCalledExactlyOnceWith("  Erika Neu ");
  expect(container.querySelector("input")).toBeNull();
  expect(container.textContent).toBe("Erika KeptRename");
});

// Spec: #345 row 1: the refusal as `values.py` builds it, in the reader's language with the field's label and
// its limit; the server's English waits behind the details.
it.each([
  ["en", { rule: "required" }, "Name: Must not be empty."],
  ["de", { rule: "required" }, "Name: Darf nicht leer sein."],
  ["de", { rule: "maximum_length", limit: 100 }, "Name: Höchstens 100 Zeichen."],
])("keeps the field open and says in %s what a refused name must be (%j)", async (language, facts, words) => {
  const problem = { type: "", title: "", status: 422, detail: "English detail", instance: "", code: "invalid_value" };
  const details = { field: "display_name", ...facts };
  vi.mocked(renameOwnAccount).mockRejectedValue(
    new UiErrorException({ kind: "problem", problem: { ...problem, requestId: "", details } }),
  );
  await renameTo("Erika Neu");
  await act(async () => {
    await i18n.changeLanguage(language);
  });

  expect(container.querySelector("input")?.value).toBe("Erika Neu");
  const notice = container.querySelector('[role="alert"]');
  expect(notice?.querySelector("details")?.textContent).toContain("English detail");
  notice?.querySelector("details")?.remove();
  expect(notice?.textContent).toContain(words);
  expect(notice?.textContent).not.toContain("English detail");
  await act(async () => {
    button(i18n.t("common.cancel")).click();
    await Promise.resolve();
  });
  expect(container.querySelector("input")).toBeNull();
  expect(container.textContent).toContain("Erika Beispiel");
});
