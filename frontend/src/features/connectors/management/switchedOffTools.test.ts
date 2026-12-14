import { describe, expect, it } from "vitest";
import { isSwitchedOff, withTool } from "./switchedOffTools";

const converter = { itemId: "fictional-converter", name: "convert_fictional_letters" };
const counter = { itemId: "fictional-counter", name: "count_fictional_words" };

describe("a PC's switched-off tools (Johannes, 14 Dec: opting in and out of tools is a preference)", () => {
  it("switches a tool off once and back on, keeping the others in their order", () => {
    const off = withTool({ switchedOffTools: [counter] }, converter, false);
    expect(off).toEqual([counter, converter]);
    expect(isSwitchedOff({ switchedOffTools: off }, converter.itemId)).toBe(true);
    expect(withTool({ switchedOffTools: off }, converter, false)).toEqual([counter, converter]);
    const on = withTool({ switchedOffTools: off }, converter, true);
    expect(on).toEqual([counter]);
    expect(isSwitchedOff({ switchedOffTools: on }, converter.itemId)).toBe(false);
  });
});
