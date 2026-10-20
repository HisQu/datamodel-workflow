import { describe, expect, it } from "vitest";
import { readCheckRun } from "../../api/content/reviewDecoders";
import { itemLifecycle } from "./itemLifecycle";

describe("the lifecycle of a process item", () => {
  it("is active when the item stores none, and absent for items without a definition", () => {
    expect(itemLifecycle({ kind: "prompt", name: "Fictional prompt" })).toEqual({ state: "active", reason: null, replacedBy: null });
    expect(itemLifecycle(null)).toBeNull();
  });

  it("is read from a step's nested definition", () => {
    const step = { kind: "step", definition: { kind: "agent", lifecycle: { state: "retired", reason: "Fictional.", replaced_by: "none" } } };
    expect(itemLifecycle(step)).toEqual({ state: "retired", reason: "Fictional.", replacedBy: "none" });
  });
});

describe("a check run's process section", () => {
  const result = { check_id: "shapes@1", kind: "shapes", status: "fail", summary: "1 violation.", findings: [{ message: "PS-1: …" }] };

  it("comes from the review's process section or a check report's process results", () => {
    const reviewed = readCheckRun({ check_run_id: "run", status: "fail", results: [], process: { results: [result] } });
    const reported = readCheckRun({ check_run_id: "run", status: "fail", results: [], process_results: [result] });
    expect(reviewed.processResults?.[0]?.findingMessages).toEqual(["PS-1: …"]);
    expect(reported.processResults).toEqual(reviewed.processResults);
  });

  it("is null when the process graph was not checked", () => {
    expect(readCheckRun({ check_run_id: "run", status: "pass", results: [], process: null }).processResults).toBeNull();
    expect(readCheckRun({ check_run_id: "run", status: "pass", results: [] }).processResults).toBeNull();
  });
});

describe("a withdrawn item", () => {
  it("is read with its reason", () => {
    const prompt = { kind: "prompt", lifecycle: { state: "withdrawn", reason: "Fictional: unsafe." } };
    expect(itemLifecycle(prompt)).toEqual({ state: "withdrawn", reason: "Fictional: unsafe.", replacedBy: null });
  });
});
