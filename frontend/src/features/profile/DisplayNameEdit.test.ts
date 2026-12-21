// @vitest-environment happy-dom
// Spec: #338 (F82, "Name: edit in place"): the Account page renames one's own account where the name is shown. The
// session then shows the name the server kept, not what was typed; a name the server refuses leaves the field open
// with the reason, and the session as it was.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { renameOwnAccount, type SignedInAccount } from "../../api/accountsApi";
import type * as AccountsApi from "../../api/accountsApi";
import { UiErrorException } from "../../errors/uiError";
import i18n from "../../i18n";
import { SessionContext, type SessionContextValue } from "../../session/sessionContext";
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
const accountRenamed = vi.fn<SessionContextValue["accountRenamed"]>();
let container: HTMLDivElement;
let root: Root;

async function renameTo(typed: string) {
  const session = { accountRenamed } as unknown as SessionContextValue;
  await act(async () => {
    root.render(
      createElement(SessionContext.Provider, { value: session }, createElement(DisplayNameEdit, { account: ACCOUNT })),
    );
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
  accountRenamed.mockReset();
  vi.mocked(renameOwnAccount).mockReset();
});

it("renames the account and the session shows the name the server kept", async () => {
  vi.mocked(renameOwnAccount).mockResolvedValue({ ...ACCOUNT, displayName: "Erika Neu" });

  await renameTo("  Erika Neu ");

  expect(renameOwnAccount).toHaveBeenCalledExactlyOnceWith("  Erika Neu ");
  expect(accountRenamed).toHaveBeenCalledExactlyOnceWith(ACCOUNT.userId, "Erika Neu");
  expect(container.querySelector("input")).toBeNull();
});

it("keeps the field open with the reason when the server refuses the name", async () => {
  const problem = { type: "", title: "", status: 422, detail: "Too long.", instance: "", code: "invalid_value" };
  vi.mocked(renameOwnAccount).mockRejectedValue(
    new UiErrorException({ kind: "problem", problem: { ...problem, requestId: "", details: {} } }),
  );

  await renameTo("Erika Neu");

  expect(accountRenamed).not.toHaveBeenCalled();
  expect(container.querySelector("input")).not.toBeNull();
  expect(container.querySelector('[role="alert"]')).not.toBeNull();
});
