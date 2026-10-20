// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ActionMenu from "./ActionMenu";

let root: Root;
let container: HTMLDivElement;
const chosen = vi.fn();

const ITEMS = [
  { id: "handOff", label: "Hand off…", onSelect: () => { chosen("handOff"); } },
  { id: "offline", label: "Go offline", onSelect: () => { chosen("offline"); }, disabled: true },
  { id: "close", label: "Close", onSelect: () => { chosen("close"); } },
];

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  act(() => { root.render(createElement(ActionMenu, { label: "More", items: ITEMS })); });
});

afterEach(() => {
  act(() => { root.unmount(); });
  container.remove();
  chosen.mockClear();
});

const button = () => container.querySelector<HTMLButtonElement>("button[aria-haspopup='menu']");
const menu = () => container.querySelector<HTMLElement>("[role='menu']");
const press = (target: Element | null, key: string) => {
  act(() => { target?.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true })); });
};

describe("the action menu", () => {
  it("is a named menu button, closed at first", () => {
    expect(button()?.textContent).toBe("More");
    expect(button()?.getAttribute("aria-expanded")).toBe("false");
    expect(menu()).toBeNull();
  });

  it("opens from the keyboard on its first item and names the menu by the button", () => {
    press(button(), "ArrowDown");
    expect(button()?.getAttribute("aria-expanded")).toBe("true");
    expect(menu()?.getAttribute("aria-labelledby")).toBe(button()?.id);
    expect(button()?.getAttribute("aria-controls")).toBe(menu()?.id);
    expect([...container.querySelectorAll("[role='menuitem']")].map((item) => item.textContent)).toEqual(["Hand off…", "Go offline", "Close"]);
    expect(document.activeElement?.textContent).toBe("Hand off…");
  });

  it("moves with the arrows past disabled items, and wraps", () => {
    press(button(), "Enter");
    press(menu(), "ArrowDown");
    expect(document.activeElement?.textContent).toBe("Close");
    press(menu(), "ArrowDown");
    expect(document.activeElement?.textContent).toBe("Hand off…");
    press(menu(), "End");
    expect(document.activeElement?.textContent).toBe("Close");
    press(menu(), "Home");
    expect(document.activeElement?.textContent).toBe("Hand off…");
  });

  it("opens on the last item with ArrowUp", () => {
    press(button(), "ArrowUp");
    expect(document.activeElement?.textContent).toBe("Close");
  });

  it("closes on Escape and returns focus to the button", () => {
    press(button(), "ArrowDown");
    press(menu(), "Escape");
    expect(menu()).toBeNull();
    expect(document.activeElement).toBe(button());
  });

  it("closes, then runs the chosen item", () => {
    act(() => { button()?.click(); });
    const close = [...container.querySelectorAll<HTMLButtonElement>("[role='menuitem']")].find((item) => item.textContent === "Close");
    act(() => { close?.click(); });
    expect(chosen).toHaveBeenCalledWith("close");
    expect(menu()).toBeNull();
    expect(document.activeElement).toBe(button());
  });

  it("closes on a click outside", () => {
    act(() => { button()?.click(); });
    act(() => { document.body.dispatchEvent(new Event("pointerdown", { bubbles: true })); });
    expect(menu()).toBeNull();
  });
});
