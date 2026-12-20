// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../i18n";
import ConfirmAction from "./ConfirmAction";

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  host.remove();
});

function confirmButton(): HTMLButtonElement {
  const button = [...document.querySelectorAll("button")].find(
    (candidate) => candidate.textContent === "Delete project",
  );
  if (button === undefined) throw new Error("No confirm button");
  return button;
}

async function type(text: string) {
  const input = document.querySelector("input");
  if (input === null) throw new Error("No confirmation field");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, text);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

// Spec: F121 (Johannes, 29 Oct): deleting a project asks for its name typed once more.
it("works only once the project's name is typed exactly", async () => {
  const onConfirm = vi.fn(() => Promise.resolve());
  await act(async () => {
    root.render(
      createElement(ConfirmAction, {
        title: "Delete Fictional Letters?",
        confirmLabel: "Delete project",
        tone: "danger",
        typedConfirmation: "Fictional Letters",
        onConfirm,
        onClose: vi.fn(),
        children: "It leaves every list.",
      }),
    );
    await Promise.resolve();
  });

  expect(confirmButton().disabled).toBe(true);
  await type("fictional letters");
  expect(confirmButton().disabled).toBe(true);
  await type("Fictional Letters");
  expect(confirmButton().disabled).toBe(false);
  await act(async () => {
    confirmButton().click();
    await Promise.resolve();
  });
  expect(onConfirm).toHaveBeenCalledOnce();
});
