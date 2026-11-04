import { expect, it } from "vitest";
import { formatCalendarDate } from "./dateTimes";

// Spec: Sol review R8 (4 Nov): a source's date stays as written, converted to no other calendar. A Julian
// 29 February 1500 (a leap day there, not in the Gregorian calendar) reads as 29 February, not 1 March.
it("formats a source's date as written, without moving a day the Gregorian calendar lacks", () => {
  expect(formatCalendarDate(1500, 2, 29, "en")).toBe("Feb 29, 1500");
  expect(formatCalendarDate(1455, 8, 26, "de")).toBe("26. Aug. 1455");
  expect(formatCalendarDate(1455, 8, null, "en")).toBe("Aug 1455");
  expect(formatCalendarDate(1455, null, null, "en")).toBe("1455");
});
