import { describe, expect, it } from "vitest";
import { itemKindOf } from "./itemKindOf";

const GENERAL = "01a183a0-9611-776d-b438-92a9e6bb2415@" + "7".repeat(40);

describe("itemKindOf", () => {
  it("reads the general item of a Workflow and of a step's definition (P-19)", () => {
    expect(itemKindOf({ kind: "workflow", kind_of: GENERAL })).toBe(GENERAL);
    expect(itemKindOf({ kind: "step", definition: { kind: "human", kind_of: GENERAL } })).toBe(GENERAL);
  });

  it("is null for an item that is a kind of none", () => {
    expect(itemKindOf({ kind: "prompt" })).toBeNull();
    expect(itemKindOf(null)).toBeNull();
  });
});
