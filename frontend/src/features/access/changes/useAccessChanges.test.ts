// @vitest-environment happy-dom
import { act, createElement, Fragment } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import AppButton from "../../../ui/buttons/AppButton";
import { useAccessChanges, type AccessChange } from "./useAccessChanges";

/** The server's refusal when the keys come on without a reason (`check_reason`, GS-4). */
const NEEDS_A_REASON = new UiErrorException({
  kind: "problem",
  problem: {
    type: "urn:dmw:error:invalid_value",
    title: "",
    status: 422,
    detail: "",
    instance: "/",
    code: "invalid_value",
    requestId: "",
    details: { field: "reason", rule: "server_keys_reason" },
  },
});

const SHOWN = {};

function Screen({ change }: { change: AccessChange }) {
  const changes = useAccessChanges(() => undefined, SHOWN);
  return createElement(
    Fragment,
    null,
    createElement(
      AppButton,
      {
        onClick: () => {
          changes.run(change);
        },
      },
      "Include",
    ),
    changes.feedback,
  );
}

let container: HTMLDivElement;
let root: Root;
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

const click = (button: HTMLButtonElement | undefined) =>
  act(async () => {
    button?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
const buttonNamed = (name: string) =>
  [...document.querySelectorAll("button")].find((button) => button.textContent === name);

// Spec: including an installation group whose own set has the server's keys switches them on
// here, which needs a reason (GS-4); the project's list doesn't show that set, so the server's
// refusal says so and the reason is asked then (Sol round 4, R3).
it("asks why when the server answers that the change switches on its keys, and sends it again with the reason", async () => {
  const apply = vi.fn((reason: string | null) =>
    reason === null ? Promise.reject(NEEDS_A_REASON) : Promise.resolve(),
  );
  const change: AccessChange = { done: "Included.", needsReason: false, reasonTitle: "Why?", apply, inverse: null };
  await act(async () => {
    root.render(createElement(Screen, { change }));
    await Promise.resolve();
  });

  await click(buttonNamed("Include"));
  expect(document.body.textContent).toContain("Why?");

  const reason = document.querySelector<HTMLTextAreaElement>("textarea");
  await act(async () => {
    if (reason === null) return;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(
      reason,
      "Fictional historians run on the keys",
    );
    reason.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await click(buttonNamed(i18n.t("access.reason.confirm")));

  expect(apply.mock.calls).toEqual([[null], ["Fictional historians run on the keys"]]);
});
