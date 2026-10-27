import { expect, it } from "vitest";
import { sideWithRoom } from "./pickerSide";

it("opens below with room there, above only near the foot of the page", () => {
  expect(sideWithRoom(370, 400, 900)).toBe("below"); // a composer high on an empty Thread
  expect(sideWithRoom(820, 850, 900)).toBe("above"); // the composer at the foot of a long Thread
  expect(sideWithRoom(40, 70, 300)).toBe("below"); // a short window: the side with more room
});
