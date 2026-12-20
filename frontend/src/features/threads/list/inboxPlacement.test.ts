import { expect, it } from "vitest";
import type { ThreadPlacement } from "../../../api/threads/placementsApi";
import { inboxPlace, nextWakeAt, snoozePresets } from "./inboxPlacement";

const snoozed: ThreadPlacement = {
  threadId: "t1",
  state: "snoozed",
  settledAt: null,
  snoozedAt: "2026-10-27T11:00:00Z",
  snoozedUntil: "2026-10-27T15:00:00Z",
  wokeAt: null,
  pinnedAt: null,
  pinRank: null,
  returnedAt: null,
};
const NOON = Date.parse("2026-10-27T12:00:00Z");

// Spec: F44, T3 Code's rule; Sol round 1 S2: the time wakes a snooze here; an early wake is module C's record, so answering the Thread doesn't undo it.
it("wakes a snoozed Thread at its time, and keeps a recorded early wake", () => {
  expect(inboxPlace(undefined, NOON)).toBe("active");
  expect(inboxPlace(snoozed, NOON)).toBe("snoozed");
  expect(inboxPlace(snoozed, Date.parse("2026-10-27T15:00:00Z"))).toBe("woke");
  expect(inboxPlace({ ...snoozed, state: "woke", wokeAt: "2026-10-27T11:30:00Z" }, NOON)).toBe("woke");
  expect(
    inboxPlace({ ...snoozed, state: "settled", settledAt: "2026-10-27T11:00:00Z", snoozedUntil: null }, NOON),
  ).toBe("settled");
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
