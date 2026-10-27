import { expect, it } from "vitest";
import { decodeStepDefinition } from "./stepDecoders";

// A fictional human step in the server's shape (`server/src/dmw/content/process/steps.py`).
const humanStep = (response: Record<string, unknown>) => ({
  kind: "human",
  name: "Fictional step",
  description: "",
  instructions: "",
  inputs: {},
  response,
});

it("reads the memory steps the DMW library ships (ADR-0031 D5)", () => {
  // Spec: HumanResponse includes keep_memory and review_memory; the web app rejected both, so
  // every memory Thread and the "Keep a memory" graph failed to read their steps.
  expect(decodeStepDefinition(humanStep({ kind: "keep_memory", origin: "origin" }))).toMatchObject({ response: { kind: "keep_memory", origin: "origin" } });
  expect(decodeStepDefinition(humanStep({ kind: "keep_memory" }))).toMatchObject({ response: { kind: "keep_memory" } });
  expect(decodeStepDefinition(humanStep({ kind: "review_memory", input: "memory" }))).toMatchObject({ response: { kind: "review_memory", input: "memory" } });
});
