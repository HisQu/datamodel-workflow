import { describe, expect, it } from "vitest";
import type { ApiSchema } from "../../../api/apiSchema";
import { toolInputValues } from "./toolRunValues";

const UNITS: ApiSchema<"ToolInput"> = { accepts: ["text_units"], required: true, description: null };
const NOTE: ApiSchema<"ToolInput"> = { accepts: ["text"], required: false, description: null };

describe("a person's tool run values (W2-6)", () => {
  it("sends text as typed and any other kind as JSON, leaving out an empty optional input", () => {
    expect(toolInputValues({ units: UNITS, note: NOTE }, { units: '[{"unit": "u1"}]', note: "" })).toEqual({
      kind: "ready",
      values: { units: [{ unit: "u1" }] },
    });
    expect(toolInputValues({ note: NOTE }, { note: "[not json] but text" })).toEqual({
      kind: "ready",
      values: { note: "[not json] but text" },
    });
  });

  it("does not run while a required input is empty or a JSON input does not parse", () => {
    expect(toolInputValues({ units: UNITS }, {})).toEqual({ kind: "missing", input: "units" });
    expect(toolInputValues({ units: UNITS }, { units: "[{" })).toEqual({ kind: "invalid", input: "units" });
  });
});
