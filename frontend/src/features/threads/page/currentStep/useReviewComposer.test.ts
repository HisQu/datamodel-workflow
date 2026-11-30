// @vitest-environment happy-dom
import { act, createElement, useLayoutEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import { DEFAULT_USER_PREFERENCES } from "../../../../api/userPreferencesApi";
import type { useUserPreferences } from "../../../profile";
import { useReviewComposer } from "./reviewComposer";

// Spec: Johannes, 30 Nov 10:20 (IM-THREAD): the person collapses the Run's message box and opens it again; Ask and
// Correction still open it (the brief), and a newer collapse wins (Sol re-check). Fictional entries and references only.
type PreferencesSnapshot = ReturnType<typeof useUserPreferences>;
let preferences: PreferencesSnapshot;
let references: readonly unknown[];
const changePreferences = vi.fn((_change: unknown) => Promise.resolve());
vi.mock("../../../profile", () => ({ useUserPreferences: () => preferences, changePreferences: (change: unknown) => changePreferences(change) }));
vi.mock("../../../chatReferences", () => ({ useChatReferences: () => references }));

const settings = (composerCollapsed: boolean, status: PreferencesSnapshot["status"] = "loaded", saving = false): PreferencesSnapshot =>
  ({ userId: "fictional-user", status, saving, error: null, preferences: { ...DEFAULT_USER_PREFERENCES, composerCollapsed } });
const review = { number: 21, author: { kind: "agent" }, payload: { kind: "human_step_requested", response: { kind: "review_change_set", input: "change_set", talk: "agent" }, inputs: [] } } as unknown as ThreadEntry;
const ASKED = [{ kind: "fictional" }];

type View = ReturnType<typeof useReviewComposer>;
let view: View;
const seen = (latest: View) => { view = latest; };
function Run({ request, composer }: { request: ThreadEntry | null; composer: HTMLElement | null }) {
  const latest = useReviewComposer(request, true, "fictional-project", null, composer);
  useLayoutEffect(() => { seen(latest); });
  return null;
}

let root: Root;
let box: HTMLDivElement;
let field: HTMLTextAreaElement;
const show = (request: ThreadEntry | null, composer: HTMLElement | null = box) => act(async () => { root.render(createElement(Run, { request, composer })); await Promise.resolve(); });
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  changePreferences.mockClear();
  references = [];
  preferences = settings(false);
  box = document.createElement("div");
  field = document.createElement("textarea");
  box.append(field);
  document.body.append(box);
  root = createRoot(document.createElement("div"));
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  box.remove();
});

it("keeps an ask waiting in the chat shown on a fresh load while the settings load, with the cursor in the box once it exists", async () => {
  references = ASKED;
  preferences = settings(false, "loading");
  await show(null, null);
  expect(view.shown).toBe(true);

  preferences = settings(true);
  await show(null, null);
  expect(view.shown).toBe(true);
  await show(null, box);
  expect(document.activeElement).toBe(field);

  // Sent: the chat is empty, and the person's choice holds again.
  references = [];
  await show(null);
  expect(view.shown).toBe(false);
});

it("lets a newer collapse in another Run win over this Run's older correction", async () => {
  await show(review);
  expect(view.shown).toBe(false);
  await act(async () => { view.open("correction"); await Promise.resolve(); });
  expect(view.shown).toBe(true);

  preferences = settings(true, "loaded", true);
  await show(review);
  expect(view.shown).toBe(false);
});

it("collapses and opens by the chevron, saving the person's choice, and lets a second press wait while it is saved", async () => {
  await show(null);
  await act(async () => { view.toggle(); await Promise.resolve(); });
  expect(changePreferences.mock.calls).toEqual([[{ composerCollapsed: true }]]);
  // The store shows the change at once, while it is saved.
  preferences = settings(true, "loaded", true);
  await show(null);
  expect(view.shown).toBe(false);

  await act(async () => { view.toggle(); await Promise.resolve(); });
  expect(changePreferences).toHaveBeenCalledTimes(1);
  expect(view.shown).toBe(false);

  preferences = settings(true);
  await show(null);
  await act(async () => { view.toggle(); await Promise.resolve(); });
  expect(changePreferences.mock.calls).toEqual([[{ composerCollapsed: true }], [{ composerCollapsed: false }]]);
  expect(view.shown).toBe(true);
});
