import { describe, expect, it } from "vitest";
import { readCheckRun } from "./reviewDecoders";
import { itemLifecycle } from "./itemLifecycle";

describe("the lifecycle of a process item", () => {
  it("is active when the item stores none, and absent for items without a definition", () => {
    expect(itemLifecycle({ kind: "prompt", name: "Fictional prompt" })).toEqual({
      state: "active",
      reason: null,
      replacedBy: null,
    });
    expect(itemLifecycle(null)).toBeNull();
    // is read from a step's nested definition.
    {
      const step = {
        kind: "step",
        definition: { kind: "agent", lifecycle: { state: "retired", reason: "Fictional.", replaced_by: "none" } },
      };
      expect(itemLifecycle(step)).toEqual({ state: "retired", reason: "Fictional.", replacedBy: "none" });
    }
    // A withdrawn item is read with its reason.
    const withdrawn = { kind: "prompt", lifecycle: { state: "withdrawn", reason: "Fictional: unsafe." } };
    expect(itemLifecycle(withdrawn)).toEqual({ state: "withdrawn", reason: "Fictional: unsafe.", replacedBy: null });
  });
});

describe("a check run's process section", () => {
  const result = {
    check_id: "shapes@1",
    kind: "shapes",
    status: "fail",
    summary: "1 violation.",
    findings: [{ message: "PS-1: …", severity: "violation" }],
    finding_count: 1,
  };

  it("comes from the review's process section or a check report's process results", () => {
    const reviewed = readCheckRun({ check_run_id: "run", status: "fail", results: [], process: { results: [result] } });
    const reported = readCheckRun({ check_run_id: "run", status: "fail", results: [], process_results: [result] });
    expect(reviewed.processResults?.[0]?.findings).toEqual([{ message: "PS-1: …", severity: "violation" }]);
    expect(reported.processResults).toEqual(reviewed.processResults);
    // is null when the process graph was not checked.
    expect(readCheckRun({ check_run_id: "run", status: "pass", results: [], process: null }).processResults).toBeNull();
    expect(readCheckRun({ check_run_id: "run", status: "pass", results: [] }).processResults).toBeNull();
    const leftOut = { check_run_id: "run", status: "pass", results: [], process_graph_not_checked: true };
    expect(readCheckRun(leftOut).processGraphNotChecked).toBe(true);
  });
});

describe("a reasoning check's rule set", () => {
  it("is read when the engine named its rules, and null in runs stored before", () => {
    const consistency = {
      check_id: "consistency",
      kind: "consistency",
      status: "pass",
      summary: "No contradiction.",
      findings: [],
      finding_count: 0,
    };
    const named = readCheckRun({
      check_run_id: "run",
      status: "pass",
      results: [{ ...consistency, rule_set: { name: "OWL 2 RL subset", rules: ["cax-dw", "eq-diff1"] } }],
    });
    expect(named.results[0]?.ruleSet).toEqual({ name: "OWL 2 RL subset", rules: ["cax-dw", "eq-diff1"] });
    expect(
      readCheckRun({ check_run_id: "run", status: "pass", results: [consistency] }).results[0]?.ruleSet,
    ).toBeNull();
  });
});
