// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ALLOWED, refused } from "../../api/access/decisionFixtures";
import i18n from "../../i18n";
import MenuButton, { type MenuSection } from "./MenuButton";

let container: HTMLDivElement;
let root: Root;
const chosen = vi.fn<(what: string) => void>();

/** The project menu's shape: a titled group, rows with a gear each, a disabled row, and a last group. */
const SECTIONS: readonly MenuSection[] = [
  {
    id: "current",
    heading: "Fictional project",
    headingIsTitle: true,
    items: [
      {
        id: "settings",
        label: "Settings",
        action: {
          kind: "select",
          onSelect: () => {
            chosen("settings");
          },
        },
      },
    ],
  },
  {
    id: "others",
    heading: "Switch to",
    items: [
      {
        id: "quellmar",
        label: "Quellmar letters",
        action: {
          kind: "select",
          onSelect: () => {
            chosen("quellmar");
          },
        },
        rowAction: {
          id: "quellmar-gear",
          label: "Settings of Quellmar letters",
          icon: "⚙",
          onSelect: () => {
            chosen("quellmar-gear");
          },
        },
      },
      {
        id: "archive",
        label: "Archived letters",
        disabled: true,
        action: {
          kind: "select",
          onSelect: () => {
            chosen("archive");
          },
        },
      },
    ],
  },
  { id: "all", items: [{ id: "help", label: "Guide", action: { kind: "open", href: "/guide/index.html" } }] },
];

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  chosen.mockReset();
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

const render = () =>
  act(async () => {
    await Promise.resolve();
    root.render(
      createElement(MenuButton, {
        sections: SECTIONS,
        renderTrigger: (trigger) => createElement("button", { ...trigger, type: "button" }, "Project"),
      }),
    );
  });
const trigger = () => container.querySelector<HTMLButtonElement>('[aria-haspopup="menu"]');
const focusedText = () =>
  (document.activeElement as HTMLElement | null)?.getAttribute("aria-label") ?? document.activeElement?.textContent;
const key = (target: Element | null, init: KeyboardEventInit) =>
  act(async () => {
    await Promise.resolve();
    target?.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init }));
  });

describe("MenuButton", () => {
  it("opens on the arrow key and walks every item, row actions included, in order, past a disabled one", async () => {
    await render();
    trigger()?.focus();
    await key(trigger(), { key: "ArrowDown" });
    expect(trigger()?.getAttribute("aria-expanded")).toBe("true");
    expect(focusedText()).toBe("Settings");
    const steps: (string | null | undefined)[] = [];
    for (let index = 0; index < 3; index += 1) {
      await key(document.activeElement, { key: "ArrowDown" });
      steps.push(focusedText());
    }
    expect(steps).toEqual(["Quellmar letters", "Settings of Quellmar letters", "Guide"]);
    await key(document.activeElement, { key: "ArrowDown" });
    expect(focusedText()).toBe("Settings");
  });

  it("opens on the last item with ArrowUp; Home and End move to the first and the last", async () => {
    await render();
    await key(trigger(), { key: "ArrowUp" });
    expect(focusedText()).toBe("Guide");
    await key(document.activeElement, { key: "Home" });
    expect(focusedText()).toBe("Settings");
    await key(document.activeElement, { key: "End" });
    expect(focusedText()).toBe("Guide");
  });

  it("is named by its button, names its groups, shows a disabled row as disabled, and gives each row action its own menu item", async () => {
    await render();
    await act(async () => {
      await Promise.resolve();
      trigger()?.click();
    });
    const menu = container.querySelector('[role="menu"]');
    expect(menu?.getAttribute("aria-labelledby")).toBe(trigger()?.id);
    expect(trigger()?.getAttribute("aria-controls")).toBe(menu?.id);
    const groups = [...container.querySelectorAll('[role="group"]')].map((group) => group.getAttribute("aria-label"));
    expect(groups).toEqual(["Fictional project", "Switch to", null]);
    expect(container.querySelector('[role="menuitem"][disabled]')?.textContent).toBe("Archived letters");
    const gear = container.querySelector('[aria-label="Settings of Quellmar letters"]');
    expect(gear?.getAttribute("role")).toBe("menuitem");
    expect(container.querySelector('a[role="menuitem"]')?.getAttribute("target")).toBe("_blank");
  });

  it("runs the chosen row action, closes, and returns focus to the button; Escape and a click outside close it too", async () => {
    await render();
    await act(async () => {
      await Promise.resolve();
      trigger()?.click();
    });
    await act(async () => {
      await Promise.resolve();
      container.querySelector<HTMLElement>('[aria-label="Settings of Quellmar letters"]')?.click();
    });
    expect(chosen).toHaveBeenCalledWith("quellmar-gear");
    expect(trigger()?.getAttribute("aria-expanded")).toBe("false");
    expect(document.activeElement).toBe(trigger());

    await key(trigger(), { key: "Enter" });
    await key(document.activeElement, { key: "Escape" });
    expect(container.querySelector('[role="menu"]')).toBeNull();
    expect(document.activeElement).toBe(trigger());

    await act(async () => {
      await Promise.resolve();
      trigger()?.click();
    });
    await act(async () => {
      await Promise.resolve();
      document.body.dispatchEvent(new Event("pointerdown", { bubbles: true }));
    });
    expect(container.querySelector('[role="menu"]')).toBeNull();
  });

  it("keeps an unavailable item in the keyboard order with its reason, and choosing it does nothing (P-B, W-22)", async () => {
    const unavailable: MenuSection = {
      id: "step",
      items: [
        {
          id: "skip",
          label: "Skip",
          disabled: true,
          unavailable: "Only the host can do this.",
          action: {
            kind: "select",
            onSelect: () => {
              chosen("skip");
            },
          },
        },
      ],
    };
    await act(async () => {
      await Promise.resolve();
      root.render(
        createElement(MenuButton, {
          sections: [unavailable],
          renderTrigger: (shown) => createElement("button", { ...shown, type: "button" }, "Change step"),
        }),
      );
    });
    trigger()?.focus();
    await key(trigger(), { key: "ArrowDown" });
    const item = document.activeElement as HTMLButtonElement | null;
    expect(item?.textContent).toBe("SkipOnly the host can do this.");
    expect(item?.getAttribute("aria-disabled")).toBe("true");
    await act(async () => {
      await Promise.resolve();
      item?.click();
    });
    expect(chosen).not.toHaveBeenCalled();
  });

  // Spec: accounts.md GS-8 and redesign R3-5 ("a menu entry needs one: the same `requires`"): an
  // entry the person may not use stays in view with why (P-B); one refused for where things are
  // isn't listed, as a refused button isn't shown.
  it("shows an item its decision refuses as unavailable with why, and leaves out one refused for where things are", async () => {
    await i18n.changeLanguage("en");
    const creating = refused({ needs: "create_projects", holders: [], deciders: [], canRequest: true });
    const core = { ...ALLOWED, refusal: "dmw_core", concern: "state" } as const;
    const decided: MenuSection = {
      id: "all",
      items: [
        {
          id: "new",
          label: "New project",
          requires: creating,
          action: {
            kind: "select",
            onSelect: () => {
              chosen("new");
            },
          },
        },
        {
          id: "core",
          label: "Into the core",
          requires: core,
          action: {
            kind: "select",
            onSelect: () => {
              chosen("core");
            },
          },
        },
      ],
    };
    await act(async () => {
      await Promise.resolve();
      root.render(
        createElement(MenuButton, {
          sections: [decided],
          renderTrigger: (shown) => createElement("button", { ...shown, type: "button" }, "Projects"),
        }),
      );
    });
    trigger()?.focus();
    await key(trigger(), { key: "ArrowDown" });

    const items = [...container.querySelectorAll('[role="menuitem"]')];
    expect(items.map((item) => item.textContent)).toEqual(["New project" + "You need “Create projects”"]);
    expect(items[0]?.getAttribute("aria-disabled")).toBe("true");
    await act(async () => {
      await Promise.resolve();
      (items[0] as HTMLButtonElement | undefined)?.click();
    });
    expect(chosen).not.toHaveBeenCalled();
  });

  // Spec: the same rule for a link item (Sol S1 of permissions revision 3 slice 4): refused, it is no link, as a
  // refused `ButtonLink` is none; it shows as the refused select item above, with why.
  it("shows a link item its decision refuses as unavailable with why, and no link", async () => {
    await i18n.changeLanguage("en");
    const creating = refused({ needs: "create_projects", holders: [], deciders: [], canRequest: true });
    const decided: MenuSection = {
      id: "all",
      items: [
        {
          id: "guide",
          label: "Project guide",
          requires: creating,
          action: { kind: "open", href: "/guide/projects.html" },
        },
      ],
    };
    await act(async () => {
      await Promise.resolve();
      root.render(
        createElement(MenuButton, {
          sections: [decided],
          renderTrigger: (shown) => createElement("button", { ...shown, type: "button" }, "Help"),
        }),
      );
    });
    trigger()?.focus();
    await key(trigger(), { key: "ArrowDown" });

    expect(container.querySelector("a[href]")).toBeNull();
    const items = [...container.querySelectorAll('[role="menuitem"]')];
    expect(items.map((item) => item.textContent)).toEqual(["Project guide" + "You need “Create projects”"]);
    expect(items[0]?.getAttribute("aria-disabled")).toBe("true");
    expect(document.activeElement).toBe(items[0]);
  });
});
