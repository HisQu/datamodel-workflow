import type { CapabilityFact } from "../protocol/messages.js";
import { factIdentity } from "./facts/capabilityFacts.js";

/** What became of one agent's catalogue rows in a report: counts only, never a row. */
export interface CatalogueBudget {
  readonly reported: number;
  /** Rows the protocol would refuse: left out. */
  readonly invalid: number;
  /** Valid rows left out because the report's fact limit was reached. */
  readonly overBudget: number;
}

export interface AssembledFacts {
  readonly facts: CapabilityFact[];
  readonly catalogues: ReadonlyMap<string, CatalogueBudget>;
}

/**
 * The facts of one capability report within the protocol's limit, with one budget for the
 * whole report (R2-5). Every fact is checked first, so an invalid one never takes room
 * (R2-4). The other facts come first: host overrides, then stored probes and observations,
 * then what agents and API routes report. The agents' catalogues share what is left,
 * after leaving out claims already made, in equal parts; a catalogue that needs less
 * passes the rest on. Whatever is left out is counted per catalogue.
 */
export function assembleReportFacts(
  others: readonly CapabilityFact[],
  catalogues: ReadonlyMap<string, readonly CapabilityFact[]>,
  limit: number,
  isValid: (fact: CapabilityFact) => boolean,
): AssembledFacts {
  const claimed = new Set<string>();
  const unique = (facts: readonly CapabilityFact[]): CapabilityFact[] =>
    facts.filter((fact) => {
      const identity = factIdentity(fact);
      if (claimed.has(identity)) return false;
      claimed.add(identity);
      return true;
    });
  const reserved = unique(others.filter(isValid)).slice(0, limit);
  const candidates = [...catalogues].map(([agentId, facts]) => {
    const valid = facts.filter(isValid);
    return { agentId, invalid: facts.length - valid.length, facts: unique(valid) };
  });
  let room = limit - reserved.length;
  const budgets = new Map<string, CatalogueBudget>();
  const kept: CapabilityFact[] = [];
  const bySize = [...candidates].sort((left, right) => left.facts.length - right.facts.length);
  bySize.forEach((candidate, index) => {
    const share = Math.floor(room / (bySize.length - index));
    const taken = candidate.facts.slice(0, Math.max(0, share));
    room -= taken.length;
    kept.push(...taken);
    budgets.set(candidate.agentId, { reported: taken.length, invalid: candidate.invalid, overBudget: candidate.facts.length - taken.length });
  });
  return { facts: [...reserved, ...kept], catalogues: budgets };
}
