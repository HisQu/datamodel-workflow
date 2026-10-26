import { describe, expect, it } from "vitest";

import { factsOf } from "../../src/capabilities/facts/capabilityFacts.js";
import { assembleReportFacts, type RoutedOverride } from "../../src/capabilities/reportFacts.js";

const rows = (agentId: string, count: number, prefix = agentId, source: "reported" | "observed" = "reported") =>
  factsOf("agent", agentId, Array.from({ length: count }, (_, index) => ({ modelId: `${prefix}-${String(index)}`, key: "context_tokens", value: 1000, evidence: "fictional catalogue" })), source);

const negatives = (agentId: string, entry: number, count: number, key = "tools"): RoutedOverride => ({
  route: `agent:${agentId}`,
  entry,
  key,
  model: "m-*",
  facts: factsOf("agent", agentId, Array.from({ length: count }, (_, index) => ({ modelId: `m-${String(index)}`, key, value: false, evidence: "connector.toml" })), "override_host"),
});

describe("one budget for a report's facts (R2-5)", () => {
  it("keeps the overrides and other facts, then shares the rest: a small catalogue passes its unused share on", () => {
    const override = negatives("b", 1, 1);
    const assembled = assembleReportFacts([override], [], new Map([["a", rows("a", 2)], ["b", rows("b", 20)], ["c", rows("c", 20)]]), 11, () => true);
    expect(assembled.facts).toHaveLength(11);
    expect(assembled.facts[0]?.source).toBe("override_host");
    expect(Object.fromEntries(assembled.catalogues)).toEqual({
      a: { reported: 2, invalid: 0, overBudget: 0 },
      b: { reported: 4, invalid: 0, overBudget: 16 },
      c: { reported: 4, invalid: 0, overBudget: 16 },
    });
  });

  it("leaves out invalid and repeated claims before counting, so they take no room", () => {
    const repeated = rows("a", 3);
    const invalid = factsOf("agent", "a", [{ modelId: "x".repeat(300), key: "context_tokens", value: 1, evidence: "fictional" }], "reported");
    const assembled = assembleReportFacts([], repeated.slice(0, 1), new Map([["a", [...invalid, ...repeated, ...repeated]]]), 3, (fact) => (fact.subject.model_id ?? "").length <= 200);
    expect(assembled.facts).toHaveLength(3);
    expect(assembled.catalogues.get("a")).toEqual({ reported: 2, invalid: 1, overBudget: 0 });
  });

  it("keeps one claim per identity: a statement over an estimate, then the newer, an equivalent once (R3-2)", () => {
    const [base] = rows("a", 1);
    if (base === undefined) throw new Error("no row");
    const estimate = { ...base, value: 200_000, provenance: "estimate" as const };
    const stated = { ...base, value: 64_000, provenance: "stated" as const, observed_at: "2026-10-26T00:00:01.000Z" };
    const newer = { ...stated, value: 72_000, observed_at: "2026-10-26T00:00:02.000Z" };
    const pick = (...facts: (typeof base)[]) => assembleReportFacts([], [], new Map([["a", facts]]), 10, () => true);
    expect(pick(estimate, stated).facts.map((fact) => fact.value)).toEqual([64_000]);
    expect(pick(stated, estimate).facts.map((fact) => fact.value)).toEqual([64_000]);
    expect(pick(stated, newer).facts.map((fact) => fact.value)).toEqual([72_000]);
    expect(pick(stated, { ...stated }).catalogues.get("a")).toEqual({ reported: 1, invalid: 0, overBudget: 0 });
  });

  it("names each override entry that does not fit, with what it expanded to (R3-4, R4-3)", () => {
    const assembled = assembleReportFacts([negatives("b", 1, 6), negatives("b", 3, 6, "image_input")], [], new Map([["a", rows("a", 3)]]), 10, () => true);
    expect(assembled.facts).toHaveLength(10);
    expect(assembled.overflowingOverrides.get("agent:b")).toEqual([{ entry: 3, key: "image_input", model: "m-*", expanded: 6, omitted: 2 }]);
    expect(assembled.omitted.size).toBe(0);
    expect(assembled.catalogues.get("a")).toEqual({ reported: 0, invalid: 0, overBudget: 3 });
  });

  it("counts optional facts that do not fit per route, and blames no override for them (R4-2)", () => {
    // The reviewer's case: alpha's stored estimates fill the report, beta reports one ordinary fact.
    const estimates = rows("alpha", 11, "fictional", "observed").map((fact) => ({ ...fact, provenance: "estimate" as const }));
    const beta = factsOf("agent", "beta", [{ modelId: null, key: "text", value: true, evidence: "fictional session" }], "reported");
    const assembled = assembleReportFacts([], [...estimates, ...beta], new Map(), 10, () => true);
    expect(assembled.facts).toHaveLength(10);
    expect(assembled.overflowingOverrides.size).toBe(0);
    expect(Object.fromEntries(assembled.omitted)).toEqual({ "agent:alpha": 1, "agent:beta": 1 });
  });
});
