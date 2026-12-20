// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { allowing } from "../api/access/decisionFixtures";
import type { PermittedAction } from "../api/permittedActions";
import i18n from "../i18n";
import { DraftGuardContext } from "../features/processAuthoring/draft/draftGuardContext";
import AccountMenu from "./AccountMenu";

const fixture = vi.hoisted(() => ({ permitted: new Set<string>(), signOut: vi.fn(() => Promise.resolve()) }));
vi.mock("../session/sessionContext", () => ({
  useSession: () => ({
    session: {
      status: "signedIn",
      session: {
        account: { displayName: "Ada Fictional", email: "ada@example.invalid", accountRole: "member" },
        decisions: allowing([...fixture.permitted] as PermittedAction[]),
      },
    },
    signOut: fixture.signOut,
  }),
}));
vi.mock("../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));

let container: HTMLDivElement;
let root: Root;

async function render(
  requestClose: (close: () => void) => void = (close) => {
    close();
  },
) {
  const guarded = createElement(
    DraftGuardContext.Provider,
    { value: { register: () => () => undefined, requestClose } },
    createElement(AccountMenu),
  );
  await act(async () => {
    root.render(createElement(MemoryRouter, null, guarded));
    await Promise.resolve();
  });
}
function avatar(): HTMLButtonElement {
  const button = container.querySelector<HTMLButtonElement>("button[aria-haspopup=menu]");
  if (button === null) throw new Error("Missing the avatar button");
  return button;
}
const items = () => [...container.querySelectorAll("[role=menuitem]")].map((item) => item.textContent);

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  fixture.permitted = new Set();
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
});

describe("the account menu", () => {
  // Spec: F14, option A (PM-3, PM-6): the avatar toggles the menu on click; identity, then the personal pages, then Sign out.
  it("opens and closes on the avatar, with whose account it is and the decided items", async () => {
    await render();
    expect(avatar().getAttribute("aria-label")).toBe("Account menu of Ada Fictional");
    expect(avatar().querySelector(".app-avatar > svg")).not.toBeNull();

    await act(async () => {
      avatar().click();
      await Promise.resolve();
    });
    expect(avatar().getAttribute("aria-expanded")).toBe("true");
    expect(container.textContent).toContain("ada@example.invalid");
    expect(items()).toEqual(["Account", "Personal preferences", "Connect this PC", "My memories", "Sign out"]);

    await act(async () => {
      avatar().click();
      await Promise.resolve();
    });
    expect(avatar().getAttribute("aria-expanded")).toBe("false");
  });

  // Spec: unsaved drafts are offered for saving before the session ends, as when leaving a page.
  it("signs out only once the unsaved-draft guard lets it", async () => {
    const requestClose = vi.fn<(close: () => void) => void>();
    fixture.signOut.mockClear();
    await render(requestClose);
    await act(async () => {
      avatar().click();
      await Promise.resolve();
    });
    const signOut = [...container.querySelectorAll<HTMLButtonElement>("[role=menuitem]")].find(
      (item) => item.textContent === "Sign out",
    );
    await act(async () => {
      signOut?.click();
      await Promise.resolve();
    });

    expect(requestClose).toHaveBeenCalledOnce();
    expect(fixture.signOut).not.toHaveBeenCalled();
    await act(async () => {
      requestClose.mock.calls[0]?.[0]();
      await Promise.resolve();
    });
    expect(fixture.signOut).toHaveBeenCalledOnce();
  });

  // Spec: Administration is for anyone holding one of its installation permissions (GS-2): someone who
  // manages accounts but not the installation's settings reaches its Groups and Accounts (Sol round 4, R2).
  // No Administration without an installation permission.
  const withAdministration = [
    "Account",
    "Personal preferences",
    "Connect this PC",
    "My memories",
    "Administration",
    "Sign out",
  ];
  it.each([
    ["manage_installation", withAdministration],
    ["manage_accounts", withAdministration],
    ["create_project", expect.not.arrayContaining(["Administration"]) as unknown],
  ])(
    "offers Administration only to someone who may manage the installation, before Sign out: %s",
    async (action, expected) => {
      fixture.permitted = new Set([action]);
      await render();
      await act(async () => {
        avatar().click();
        await Promise.resolve();
      });

      expect(items()).toEqual(expected);
    },
  );
});
