// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ActionMenu from "./ActionMenu";

let root: Root;
let container: HTMLDivElement;
const chosen = vi.fn();

const ITEMS = [
  {
    id: "handOff",
    label: "Hand off…",
    onSelect: () => {
      chosen("handOff");
    },
  },
  {
    id: "offline",
    label: "Go offline",
    onSelect: () => {
      chosen("offline");
    },
    disabled: true,
  },
  {
    id: "close",
    label: "Close",
    onSelect: () => {
      chosen("close");
    },
  },
];

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  act(() => {
    root.render(createElement(ActionMenu, { label: "More", items: ITEMS }));
  });
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  chosen.mockClear();
});

const button = () => container.querySelector<HTMLButtonElement>("button[aria-haspopup='menu']");
const menu = () => container.querySelector<HTMLElement>("[role='menu']");
const press = (target: Element | null, key: string) => {
  act(() => {
    target?.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
  });
};

// The menu's mechanics are the shared MenuButton's (its own test); this adapter brings its labelled trigger and maps each item.
describe("the action menu", () => {
  it("opens from its labelled button's keyboard, skips a disabled item and runs the chosen one", () => {
    expect(menu()).toBeNull();
    press(button(), "ArrowDown");
    expect(document.getElementById(menu()?.getAttribute("aria-labelledby") ?? "")?.textContent).toBe("More");
    expect(document.activeElement?.textContent).toBe("Hand off…");
    press(menu(), "ArrowDown");
    expect(document.activeElement?.textContent).toBe("Close");
    act(() => {
      (document.activeElement as HTMLElement | null)?.click();
    });
    expect(chosen).toHaveBeenCalledExactlyOnceWith("close");
    expect(menu()).toBeNull();
  });
});
