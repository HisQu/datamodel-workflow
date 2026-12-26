// @vitest-environment happy-dom
import { act, createElement, createRef } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { OutlineRow } from "../outline/reviewOutline";
import { fictionalReview } from "../state/reviewFixtures";
import FocusPane from "./FocusPane";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../conflicts/conflictTermNames", () => ({ useReviewTermNames: () => ({}) }));

const ROW = {
  key: "check:fictional",
  name: "A fictional check",
  group: "checks",
  myMark: null,
  unit: { key: "check:fictional", kind: "check", items: [] },
} as unknown as OutlineRow;

// Spec: SOT-02 slice 1c: a mark waits while the units and the review name different heads (`canMark`). A note already
// open is the person's work: it stays as written and is sent only once the unit can be marked again.
it("keeps an open note while the unit can't be marked, and sends it once it can", () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  // A form submits only within the document.
  document.body.append(container);
  const root = createRoot(container);
  const onMark = vi.fn();
  const others = { onMarkUnit: vi.fn(), onMarkAll: vi.fn(), onOpenUnit: vi.fn(), onComment: vi.fn() };
  const show = (canMark: boolean) => {
    const pane = createElement(FocusPane, {
      ...others,
      row: ROW,
      rows: [ROW],
      review: fictionalReview(),
      candidates: null,
      definitions: {},
      discussion: null,
      othersHere: [],
      canEdit: false,
      canMark,
      canMarkInBulk: canMark,
      technical: false,
      editing: null,
      noteInput: createRef<HTMLTextAreaElement>(),
      noteRequests: 0,
      onMark,
      onFocusItem: vi.fn(),
      onEditDone: vi.fn(),
      onChanged: vi.fn(),
    });
    act(() => {
      root.render(createElement(MemoryRouter, null, pane));
    });
  };
  const press = (label: string) => {
    const button = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
    act(() => {
      button?.click();
    });
  };
  const note = () => container.querySelector("textarea");

  show(true);
  press("reviews.curation.marks.needsChange");
  act(() => {
    const field = note();
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(field, "Fictional note");
    field?.dispatchEvent(new Event("input", { bubbles: true }));
  });
  show(false);
  press("reviews.curation.marks.sendNote");
  expect(onMark).not.toHaveBeenCalled();
  expect(note()?.value).toBe("Fictional note");
  show(true);
  press("reviews.curation.marks.sendNote");
  expect(onMark).toHaveBeenCalledWith("needs_change", "Fictional note");
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
});
