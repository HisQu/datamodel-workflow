// @vitest-environment happy-dom
// Spec: content.md D-17: a save based on another version than the change set holds is refused. The person reads what
// that means and is led to the version it holds, beside the draft. The answer is the
// server's own (`item_edits.py`: `current_version` is the item at its version). Fictional.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { UiError } from "../../../errors/uiError";
import i18n from "../../../i18n";
import RefusedSave from "./RefusedSave";

const open = vi.hoisted(() => vi.fn());
vi.mock("../../../shell/workspace", async (original) => ({ ...(await original()), useWorkspace: () => ({ open }) }));

const ITEM = "0192f0e2-aaaa-7000-8000-000000000001";
const HELD = `${ITEM}@${"b".repeat(40)}`;
const conflict = (details: object): UiError =>
  ({
    kind: "problem",
    problem: {
      type: "urn:dmw:error:content_version_conflict",
      title: "Conflict",
      status: 409,
      detail: "The item has another version than the one the edit is based on; read it again.",
      instance: "",
      code: "content_version_conflict",
      requestId: "request-1",
      details,
    },
  }) as unknown as UiError;
let root: Root;
let page: HTMLElement;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  open.mockClear();
  await i18n.changeLanguage("en");
  page = document.createElement("div");
  root = createRoot(page);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});
async function show(error: UiError, into: string | null): Promise<void> {
  await act(async () => {
    root.render(createElement(RefusedSave, { error, into }));
    await Promise.resolve();
  });
}

it("says that the change set already changes the item, and opens its version beside the draft", async () => {
  await show(conflict({ item_id: ITEM, based_on: "a".repeat(40), current_version: HELD }), "change-set-1");
  expect(page.textContent).toContain("This change set already changes this item");
  expect(page.textContent).not.toContain("Someone changed this");
  const way = [...page.querySelectorAll("button")].find(
    (button) => button.textContent === "Open the change set's version",
  );
  way?.click();
  const [route, options] = open.mock.calls[0] as [string, object];
  expect(decodeURIComponent(route)).toBe(`/items/${HELD}/edit?into=change-set-1`);
  expect(options).toEqual({ placement: "newTab" });
});

it.each([
  ["a change set whose head moved", conflict({ change_set_id: "change-set-1" }), "change-set-1"],
  ["a new change set", conflict({ item_id: ITEM, current_version: HELD }), null],
] as const)("keeps the general words for %s", async (_what, error, into) => {
  await show(error, into);
  expect(page.textContent).toContain("Someone changed this in the meantime");
  expect(page.textContent).not.toContain("Open the change set's version");
});
