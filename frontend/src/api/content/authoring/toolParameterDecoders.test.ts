import { expect, it } from "vitest";
import { JsonContractError } from "../../http/jsonDecoding";
import { decodeToolParameter } from "./toolParameterDecoders";

// Spec: ADR-0032 D8: explicit input declarations keep parameter contracts without adding absent fields.
it.each([
  { type: "boolean" },
  { type: "integer", default: 0, minimum: null, maximum: 5 },
  { type: "number", default: 0.5 },
  { type: "string", pattern: "^a+$", description: null },
  { type: "enum", values: ["a", "b"], default: "a" },
])("keeps the stored parameter contract %j", (stored) => {
  expect(decodeToolParameter(stored)).toEqual(stored);
});

// Spec: jsonDecoding rejects malformed API values rather than replacing them with null.
it.each([
  { type: "boolean", default: "true" },
  { type: "integer", minimum: "1" },
  { type: "integer", default: 1.5 },
  { type: "number", maximum: false },
  { type: "string", pattern: 42 },
  { type: "enum", values: ["a"], description: 42 },
])("rejects the malformed parameter contract %j", (stored) => {
  expect(() => decodeToolParameter(stored)).toThrow(JsonContractError);
});
