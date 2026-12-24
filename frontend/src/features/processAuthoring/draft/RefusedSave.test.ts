// @vitest-environment happy-dom
// Spec: content.md D-17: a save based on another version than the change set holds is refused. The person reads what
// that means and is led to the version it holds, its editor saving into the same change set. The answer is the
// server's own (`item_edits.py`: `current_version` is the item at its version). Fictional.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it } from "vitest";
import type { UiError } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import RefusedSave from "./RefusedSave";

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
function shown(error: UiError, into: string | null): HTMLElement {
  const page = document.createElement("div");
  const notice = createElement(RefusedSave, { error, into });
  page.innerHTML = renderToStaticMarkup(createElement(MemoryRouter, null, withWorkspace(notice)));
  return page;
}

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

it("says that the change set already changes the item, and opens its version to save there", () => {
  const page = shown(conflict({ item_id: ITEM, based_on: "a".repeat(40), current_version: HELD }), "change-set-1");
  expect(page.textContent).toContain("This change set already changes this item");
  expect(page.textContent).not.toContain("Someone changed this");
  const link = page.querySelector("a");
  expect(link?.textContent).toBe("Open the change set's version");
  expect(decodeURIComponent(link?.getAttribute("href") ?? "")).toContain(`/items/${HELD}/edit?into=change-set-1`);
});

it.each([
  ["a change set whose head moved", conflict({ change_set_id: "change-set-1" }), "change-set-1"],
  ["a new change set", conflict({ item_id: ITEM, current_version: HELD }), null],
] as const)("keeps the general words for %s", (_what, error, into) => {
  const page = shown(error, into);
  expect(page.textContent).toContain("Someone changed this in the meantime");
  expect(page.querySelector("a")).toBeNull();
});
