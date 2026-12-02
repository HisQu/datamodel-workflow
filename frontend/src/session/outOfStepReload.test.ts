// @vitest-environment happy-dom
import { beforeEach, expect, it } from "vitest";
import { mayReloadOutOfStep, RELOAD_AGAIN_AFTER_MILLISECONDS } from "./outOfStepReload";

const NOW = Date.parse("2026-11-30T15:00:00Z");

beforeEach(() => {
  window.sessionStorage.clear();
});

// Spec: Sol re-check 5 P2 (session isolation, 30 Nov): a tab out of step with its session loads the page again by itself,
// but not in a loop across the loads: at most once a minute, then the person signs in again instead.
it("lets a tab load the page again by itself at most once a minute, across loads", () => {
  const storage = () => window.sessionStorage;
  expect(mayReloadOutOfStep(storage, NOW)).toBe(true);
  // The page that loaded next keeps the tab's session storage.
  expect(mayReloadOutOfStep(storage, NOW + RELOAD_AGAIN_AFTER_MILLISECONDS - 1)).toBe(false);
  expect(mayReloadOutOfStep(storage, NOW + RELOAD_AGAIN_AFTER_MILLISECONDS)).toBe(true);
});

it("doesn't reload by itself when it can't keep the bound", () => {
  const refused = () => {
    throw new DOMException("Storage is blocked.", "SecurityError");
  };
  expect(mayReloadOutOfStep(refused, NOW)).toBe(false);
});
