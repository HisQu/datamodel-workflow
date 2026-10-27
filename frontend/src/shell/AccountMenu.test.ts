// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../i18n";
import AccountMenu from "./AccountMenu";

const fixture = vi.hoisted(() => ({ permitted: new Set<string>() }));
vi.mock("../session/sessionContext", () => ({
  useSession: () => ({
    session: { status: "signedIn", session: { account: { displayName: "Ada Fictional", email: "ada@example.invalid", accountRole: "member" }, permittedActions: fixture.permitted } },
    signOut: vi.fn(() => Promise.resolve()),
  }),
}));

let container: HTMLDivElement;
let root: Root;

async function render() {
  await act(async () => { root.render(createElement(MemoryRouter, null, createElement(AccountMenu))); await Promise.resolve(); });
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
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

describe("the account menu", () => {
  // Spec: F14, option A (PM-3, PM-6): the avatar toggles the menu on click; identity, then the personal pages, then Sign out.
  it("opens and closes on the avatar, with whose account it is and the decided items", async () => {
    await render();
    expect(avatar().getAttribute("aria-label")).toBe("Account menu of Ada Fictional");
    expect(avatar().textContent).toBe("AF");

    await act(async () => { avatar().click(); await Promise.resolve(); });
    expect(avatar().getAttribute("aria-expanded")).toBe("true");
    expect(container.textContent).toContain("ada@example.invalid");
    expect(items()).toEqual(["Profile and account", "Personal preferences", "Connectors", "Sign out"]);

    await act(async () => { avatar().click(); await Promise.resolve(); });
    expect(avatar().getAttribute("aria-expanded")).toBe("false");
  });

  it("offers Administration to administrators only, before Sign out", async () => {
    fixture.permitted = new Set(["manage_installation"]);
    await render();
    await act(async () => { avatar().click(); await Promise.resolve(); });

    expect(items()).toEqual(["Profile and account", "Personal preferences", "Connectors", "Administration", "Sign out"]);
  });
});
