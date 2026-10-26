import { describe, expect, it } from "vitest";

import { factsOf } from "../../src/capabilities/facts/capabilityFacts.js";
import { assembleReportFacts } from "../../src/capabilities/reportFacts.js";

const rows = (agentId: string, count: number, prefix = agentId) =>
  factsOf("agent", agentId, Array.from({ length: count }, (_, index) => ({ modelId: `${prefix}-${String(index)}`, key: "context_tokens", value: 1000, evidence: "fictional catalogue" })), "reported");

describe("one budget for a report's facts (R2-5)", () => {
  it("keeps the other facts, then shares the rest: a small catalogue passes its unused share on", () => {
    const override = factsOf("agent", "b", [{ modelId: null, key: "tools", value: false, evidence: "connector.toml: fictional" }], "override_host");
    const assembled = assembleReportFacts(override, new Map([["a", rows("a", 2)], ["b", rows("b", 20)], ["c", rows("c", 20)]]), 11, () => true);
    expect(assembled.facts).toHaveLength(11);
    expect(assembled.facts[0]).toEqual(override[0]);
    expect(Object.fromEntries(assembled.catalogues)).toEqual({
      a: { reported: 2, invalid: 0, overBudget: 0 },
      b: { reported: 4, invalid: 0, overBudget: 16 },
      c: { reported: 4, invalid: 0, overBudget: 16 },
    });
  });

  it("leaves out invalid and repeated claims before counting, so they take no room", () => {
    const repeated = rows("a", 3);
    const invalid = factsOf("agent", "a", [{ modelId: "x".repeat(300), key: "context_tokens", value: 1, evidence: "fictional" }], "reported");
    const assembled = assembleReportFacts(repeated.slice(0, 1), new Map([["a", [...invalid, ...repeated, ...repeated]]]), 3, (fact) => (fact.subject.model_id ?? "").length <= 200);
    expect(assembled.facts).toHaveLength(3);
    expect(assembled.catalogues.get("a")).toEqual({ reported: 2, invalid: 1, overBudget: 0 });
  });

  it("keeps one claim per identity: a statement over an estimate, then the newer, an equivalent once (R3-2)", () => {
    const [base] = rows("a", 1);
    if (base === undefined) throw new Error("no row");
    const estimate = { ...base, value: 200_000, provenance: "estimate" as const };
    const stated = { ...base, value: 64_000, provenance: "stated" as const, observed_at: "2026-10-26T00:00:01.000Z" };
    const newer = { ...stated, value: 72_000, observed_at: "2026-10-26T00:00:02.000Z" };
    const pick = (...facts: (typeof base)[]) => assembleReportFacts([], new Map([["a", facts]]), 10, () => true);
    expect(pick(estimate, stated).facts.map((fact) => fact.value)).toEqual([64_000]);
    expect(pick(stated, estimate).facts.map((fact) => fact.value)).toEqual([64_000]);
    expect(pick(stated, newer).facts.map((fact) => fact.value)).toEqual([72_000]);
    expect(pick(stated, { ...stated }).catalogues.get("a")).toEqual({ reported: 1, invalid: 0, overBudget: 0 });
  });

  it("counts per route the facts before the catalogues that do not fit (R3-4)", () => {
    const overrides = factsOf("agent", "b", Array.from({ length: 12 }, (_, index) => ({ modelId: `m-${String(index)}`, key: "tools", value: false, evidence: "connector.toml" })), "override_host");
    const assembled = assembleReportFacts(overrides, new Map([["a", rows("a", 3)]]), 10, () => true);
    expect(assembled.facts).toHaveLength(10);
    expect(Object.fromEntries(assembled.overflow)).toEqual({ "agent:b": 2 });
    expect(assembled.catalogues.get("a")).toEqual({ reported: 0, invalid: 0, overBudget: 3 });
  });
});
