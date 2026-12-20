// @vitest-environment happy-dom
import { act, createElement, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import ModalShell from "./ModalShell";

interface HarnessProps {
  /** The child dialog can't close, as while it saves. */
  childPending?: boolean;
  /** The child's first field focuses itself on mount, as a form field with autofocus does. */
  childFocusesItself?: boolean;
  /** The parent's button that opened the child goes away while the child is open. */
  openerGoes?: boolean;
  onParentClose?: () => void;
}

/** A parent dialog that opens a child dialog from inside it, as a drawer's "Ask the agent" does. */
function Harness({
  childPending = false,
  childFocusesItself = false,
  openerGoes = false,
  onParentClose,
}: HarnessProps) {
  const [parent, setParent] = useState(false);
  const [child, setChild] = useState(false);
  const childDialog = createElement(ModalShell, {
    key: "child",
    title: "Fictional child",
    closeDisabled: childPending,
    onClose: () => {
      setChild(false);
    },
    children: [
      createElement("input", {
        key: "first",
        id: "child-first",
        "aria-label": "First",
        ref: childFocusesItself
          ? (input: HTMLInputElement | null) => {
              input?.focus();
            }
          : undefined,
      }),
      createElement("input", { key: "middle", id: "child-middle", "aria-label": "Middle" }),
      createElement("button", { key: "last", type: "button", id: "child-last" }, "Send"),
    ],
  });
  return createElement(
    "div",
    null,
    createElement(
      "button",
      {
        type: "button",
        id: "opener",
        onClick: () => {
          setParent(true);
        },
      },
      "Open",
    ),
    parent
      ? createElement(ModalShell, {
          title: "Fictional dialog",
          subtitle: "What it is for",
          onClose: () => {
            onParentClose?.();
            setParent(false);
          },
          children: [
            createElement("input", { key: "field", id: "first-field", "aria-label": "Name" }),
            openerGoes && child
              ? null
              : createElement(
                  "button",
                  {
                    key: "open-child",
                    type: "button",
                    id: "open-child",
                    onClick: () => {
                      setChild(true);
                    },
                  },
                  "Ask",
                ),
            createElement("button", { key: "save", type: "button", id: "last-button" }, "Save"),
            child ? childDialog : null,
          ],
        })
      : null,
  );
}

let container: HTMLDivElement;
let root: Root;
const render = (props: HarnessProps = {}) =>
  act(async () => {
    await Promise.resolve();
    root.render(createElement(Harness, props));
  });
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
});

const byId = (id: string) => document.getElementById(id);
const dialogs = () => [...document.querySelectorAll<HTMLElement>('[role="dialog"]')];
const act0 = (action: () => void) =>
  act(async () => {
    await Promise.resolve();
    action();
  });
/** Dispatches a keydown on `target` and says whether something cancelled it. */
const key = async (target: Element | null, init: KeyboardEventInit) => {
  const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
  await act0(() => {
    target?.dispatchEvent(event);
  });
  return event.defaultPrevented;
};
const closeButtonOf = (dialog: HTMLElement | undefined) =>
  dialog?.querySelector<HTMLElement>(`[aria-label="${i18n.t("common.close")}"]`);
const openBoth = async () => {
  byId("opener")?.focus();
  await act0(() => {
    byId("opener")?.click();
  });
  byId("open-child")?.focus();
  await act0(() => {
    byId("open-child")?.click();
  });
};

describe("ModalShell", () => {
  it("moves focus in, makes the page behind inert, and gives focus back on close", async () => {
    await render();
    byId("opener")?.focus();
    await act0(() => {
      byId("opener")?.click();
    });
    const [dialog] = dialogs();
    expect(document.activeElement).toBe(dialog);
    expect(container.inert).toBe(true);
    expect(byId(dialog?.getAttribute("aria-describedby") ?? "")?.textContent).toBe("What it is for");
    await key(dialog ?? null, { key: "Escape" });
    expect(dialogs()).toHaveLength(0);
    expect(container.inert).toBe(false);
    expect(document.activeElement).toBe(byId("opener"));
    // still closes on Escape after the focused control was disabled and focus fell to the page.
    await render();
    await act0(() => {
      byId("opener")?.click();
    });
    byId("last-button")?.focus();
    (document.activeElement as HTMLElement | null)?.blur();
    expect(document.activeElement).toBe(document.body);
    await key(document.body, { key: "Escape" });
    expect(dialogs()).toHaveLength(0);
  });

  it("keeps Tab inside the dialog", async () => {
    await render();
    await act0(() => {
      byId("opener")?.click();
    });
    byId("last-button")?.focus();
    await key(byId("last-button"), { key: "Tab" });
    // The close button in the header is the first control.
    expect(document.activeElement).toBe(closeButtonOf(dialogs()[0]));
    await key(document.activeElement, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(byId("last-button"));
    // lets Tab move between the child's controls and wraps it at both ends.
    {
      await render();
      await openBoth();
      const child = dialogs()[1];
      byId("child-first")?.focus();
      expect(await key(byId("child-first"), { key: "Tab" })).toBe(false);
      byId("child-middle")?.focus();
      expect(await key(byId("child-middle"), { key: "Tab", shiftKey: true })).toBe(false);
      byId("child-last")?.focus();
      expect(await key(byId("child-last"), { key: "Tab" })).toBe(true);
      expect(document.activeElement).toBe(closeButtonOf(child));
      expect(await key(document.activeElement, { key: "Tab", shiftKey: true })).toBe(true);
      expect(document.activeElement).toBe(byId("child-last"));
    }
  });

  describe("nested", () => {
    it("keeps Escape from the parent while the child can't close", async () => {
      const onParentClose = vi.fn();
      await render({ childPending: true, onParentClose });
      await openBoth();
      await key(byId("child-first"), { key: "Escape" });
      expect(dialogs()).toHaveLength(2);
      expect(onParentClose).not.toHaveBeenCalled();
    });

    it("closes only the child on Escape and gives focus back inside the parent", async () => {
      const onParentClose = vi.fn();
      await render({ onParentClose });
      await openBoth();
      await key(byId("child-first"), { key: "Escape" });
      expect(dialogs()).toHaveLength(1);
      expect(onParentClose).not.toHaveBeenCalled();
      expect(document.activeElement).toBe(byId("open-child"));
      // gives focus to the parent dialog when the child's opener has gone.
      await render({ openerGoes: true });
      await openBoth();
      expect(byId("open-child")).toBeNull();
      await key(byId("child-first"), { key: "Escape" });
      expect(document.activeElement).toBe(dialogs()[0]);
      // gives focus back to the opener when a control in the dialog focused itself on mount.
      await render({ childFocusesItself: true });
      await openBoth();
      expect(document.activeElement).toBe(byId("child-first"));
      await key(byId("child-first"), { key: "Escape" });
      expect(document.activeElement).toBe(byId("open-child"));
    });
  });
});
