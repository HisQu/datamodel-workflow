import { expect, it } from "vitest";
import type { ThreadPlacement } from "../../../api/threads/placementsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { inboxPlace, nextWakeAt, snoozePresets } from "./inboxPlacement";

const summary = (facts: Partial<ThreadSummary> = {}): ThreadSummary => ({
  threadId: "t1",
  projectId: "project",
  title: "Fictional letters",
  parent: null,
  state: "live",
  host: "ada",
  lastEntryNumber: 3,
  lastEntryAt: "2026-10-27T10:00:00Z",
  openTurn: null,
  openHumanStepEntry: null,
  lastTurnFailed: false,
  workflowStepFailed: false,
  subject: null,
  ...facts,
});
const snoozed: ThreadPlacement = { threadId: "t1", state: "snoozed", settledAt: null, snoozedAt: "2026-10-27T11:00:00Z", snoozedUntil: "2026-10-27T15:00:00Z" };
const NOON = Date.parse("2026-10-27T12:00:00Z");

// Spec: F44, T3 Code's rule: a snoozed Thread wakes at its time, or early when it asks for input or fails after snoozing.
it("wakes a snoozed Thread at its time, or early only for input or a failure since the snooze", () => {
  expect(inboxPlace(undefined, summary(), NOON)).toBe("active");
  expect(inboxPlace(snoozed, summary(), NOON)).toBe("snoozed");
  expect(inboxPlace(snoozed, summary(), Date.parse("2026-10-27T15:00:00Z"))).toBe("woke");
  expect(inboxPlace(snoozed, summary({ openHumanStepEntry: 4, lastEntryAt: "2026-10-27T11:30:00Z" }), NOON)).toBe("woke");
  expect(inboxPlace(snoozed, summary({ lastTurnFailed: true, lastEntryAt: "2026-10-27T11:30:00Z" }), NOON)).toBe("woke");
  // Asked for input before the snooze, or finished work since: still snoozed.
  expect(inboxPlace(snoozed, summary({ openHumanStepEntry: 4 }), NOON)).toBe("snoozed");
  expect(inboxPlace(snoozed, summary({ lastEntryAt: "2026-10-27T11:30:00Z" }), NOON)).toBe("snoozed");
  expect(inboxPlace({ ...snoozed, state: "settled", settledAt: "2026-10-27T11:00:00Z", snoozedUntil: null }, summary({ openHumanStepEntry: 9 }), NOON)).toBe("settled");
});

it("names the next snooze to end, so the list wakes it on time", () => {
  const later = { ...snoozed, threadId: "t2", snoozedUntil: "2026-10-28T09:00:00Z" };
  expect(nextWakeAt([later, snoozed], NOON)).toBe(Date.parse("2026-10-27T15:00:00Z"));
  expect(nextWakeAt([snoozed], Date.parse("2026-10-27T16:00:00Z"))).toBeNull();
});

// Spec: F44, T3 Code's choices: 1 hour, 3 hours, this evening while over an hour away, tomorrow 9:00, next Monday 9:00 unless tomorrow.
it("offers T3 Code's snooze choices in local time", () => {
  const tuesdayMorning = new Date(2026, 9, 27, 10, 0);
  expect(snoozePresets(tuesdayMorning).map((preset) => [preset.key, preset.until.getTime()])).toEqual([
    ["hour", new Date(2026, 9, 27, 11, 0).getTime()],
    ["threeHours", new Date(2026, 9, 27, 13, 0).getTime()],
    ["evening", new Date(2026, 9, 27, 18, 0).getTime()],
    ["tomorrow", new Date(2026, 9, 28, 9, 0).getTime()],
    ["nextWeek", new Date(2026, 10, 2, 9, 0).getTime()],
  ]);
  const sundayEvening = new Date(2026, 10, 1, 17, 30);
  expect(snoozePresets(sundayEvening).map((preset) => preset.key)).toEqual(["hour", "threeHours", "tomorrow"]);
});
