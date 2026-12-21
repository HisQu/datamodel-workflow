import { describe, expect, it } from "vitest";
import { JsonContractError } from "../http/jsonDecoding";
import { OPEN_DOMAIN, readPreparedWorkflow, readStepPlan } from "./stepPlans";

// Spec: WD-4 L-1b (the product lead's decision, 31 Oct): a plan's input filled by an earlier step's
// output carries module C's summary, read through the generated validator; the shape has one owner.
const plan = (input: Record<string, unknown>) => ({
  step_key: "review",
  name: "Review",
  step_kind: "human",
  ready: true,
  waits_for: [],
  reasons: [],
  inputs: [
    {
      name: "annotations",
      label: "Annotations",
      description: "",
      accepts: [],
      required: true,
      default: null,
      presentations: [],
      ...input,
    },
  ],
  asked: [],
  needs_person: true,
  uses_llm: false,
});

describe("a planned input an earlier step filled", () => {
  it("holds what that step made at a glance, never as a value an editor takes", () => {
    const summary = { name: "result", kind: "annotations", entry: 9, count: 3 };
    const [input] = readStepPlan(plan({ value_source: "wired_output", value: summary })).inputs;
    expect(input?.made).toEqual(summary);
    expect(input?.value).toBeNull();
    // keeps a value another source gives as that value.
    {
      const [input] = readStepPlan(plan({ value_source: "workflow_default", value: "Keep it short." })).inputs;
      expect(input?.value).toBe("Keep it short.");
      expect(input?.made).toBeNull();
    }
  });

  it("refuses a summary that breaks C's schema", () => {
    expect(() =>
      readStepPlan(
        plan({
          value_source: "carried_output",
          value: "Annotations of document fictional-1 with label list fictional-2:",
        }),
      ),
    ).toThrow(JsonContractError);
  });
});

// Spec: ADR-0032 Amendment 3: module B names every input's views; an answer that names none comes from another
// release of the server, so it is a contract error, which offers a reload, never "no view".
it("refuses a planned input without the views module B names for it", () => {
  const { presentations: _dropped, ...older } = plan({ value_source: "missing", value: null }).inputs[0] ?? {};
  expect(() => readStepPlan({ ...plan({}), inputs: [older] })).toThrow(JsonContractError);
});

// Spec: #230 (the orchestrator's brief of 25 Nov): what a tool parameter declares reaches every field that gives it a
// value, a start's and a step's alike, from the one body module B answers with.
describe("a planned input's declared values", () => {
  const constraints = { minimum: 1, maximum: 100, enum: ["annotation", "modelling"] };
  const domain = { minimum: 1, maximum: 100, choices: ["annotation", "modelling"] };

  it("reads the same at a step and at a start", () => {
    const [stepInput] = readStepPlan(plan({ value_source: "missing", value: null, constraints })).inputs;
    const prepared = readPreparedWorkflow({
      reference: "fictional@1",
      ready: false,
      disabled_reasons: [],
      inputs: [
        {
          name: "pool",
          label: "Pool",
          description: "",
          accepts: [],
          required: true,
          default: null,
          value_source: "missing",
          value: null,
          destination: "select.pool",
          constraints,
          presentations: [],
        },
      ],
      steps: [],
      asked: [],
    });
    expect(stepInput?.domain).toEqual(domain);
    expect(prepared.inputs[0]?.domain).toEqual(domain);
    // declares nothing for an input that is no tool parameter.
    {
      const [input] = readStepPlan(plan({ value_source: "missing", value: null, constraints: {} })).inputs;
      expect(input?.domain).toEqual(OPEN_DOMAIN);
    }
  });

  it("refuses a bound that is not a number", () => {
    expect(() => readStepPlan(plan({ value_source: "missing", value: null, constraints: { minimum: "one" } }))).toThrow(
      JsonContractError,
    );
  });
});
