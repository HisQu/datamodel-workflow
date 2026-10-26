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
  /**
   * Per route (`agent:<id>`, `api_key:<id>`), how many of the facts that come before every
   * catalogue did not fit the report (R3-4). Such a route cannot be reported truthfully.
   */
  readonly overflow: ReadonlyMap<string, number>;
}

/**
 * The facts of one capability report within the protocol's limit, with one budget for the
 * whole report (R2-5). Every fact is checked first, so an invalid one never takes room
 * (R2-4). One claim per identity (route, model, key, source) is kept: a repeated equivalent
 * claim is dropped, otherwise a stated one wins over an estimate and a newer one over an
 * older (R3-2). The other facts come first: host overrides, then stored probes and
 * observations, then what agents and API routes report; whatever of them does not fit is
 * counted per route. The agents' catalogues share what is left in equal parts, a smaller
 * one passing its unused part on, and what they lose is counted per catalogue. Facts are
 * taken by iteration, never spread into a call, so no list is too long (R3-5).
 */
export function assembleReportFacts(
  others: Iterable<CapabilityFact>,
  catalogues: ReadonlyMap<string, Iterable<CapabilityFact>>,
  limit: number,
  isValid: (fact: CapabilityFact) => boolean,
): AssembledFacts {
  const winners = new Map<string, { fact: CapabilityFact; agentId: string | null }>();
  const offer = (fact: CapabilityFact, agentId: string | null): void => {
    const identity = factIdentity(fact);
    const held = winners.get(identity);
    if (held === undefined || preferred(fact, held.fact)) winners.set(identity, { fact, agentId });
  };
  for (const fact of others) if (isValid(fact)) offer(fact, null);
  const invalid = new Map<string, number>();
  for (const [agentId, facts] of catalogues) {
    invalid.set(agentId, 0);
    for (const fact of facts) {
      if (isValid(fact)) offer(fact, agentId);
      else invalid.set(agentId, (invalid.get(agentId) ?? 0) + 1);
    }
  }

  const kept: CapabilityFact[] = [];
  const overflow = new Map<string, number>();
  const ofCatalogue = new Map<string, CapabilityFact[]>([...catalogues.keys()].map((agentId) => [agentId, []]));
  for (const { fact, agentId } of winners.values()) {
    if (agentId !== null) ofCatalogue.get(agentId)?.push(fact);
    else if (kept.length < limit) kept.push(fact);
    else {
      const route = `${fact.subject.route_kind}:${fact.subject.route_id}`;
      overflow.set(route, (overflow.get(route) ?? 0) + 1);
    }
  }

  let room = limit - kept.length;
  const budgets = new Map<string, CatalogueBudget>();
  const bySize = [...ofCatalogue].sort(([, left], [, right]) => left.length - right.length);
  bySize.forEach(([agentId, facts], index) => {
    const taken = Math.min(facts.length, Math.max(0, Math.floor(room / (bySize.length - index))));
    for (let position = 0; position < taken; position += 1) kept.push(facts[position] as CapabilityFact);
    room -= taken;
    budgets.set(agentId, { reported: taken, invalid: invalid.get(agentId) ?? 0, overBudget: facts.length - taken });
  });
  return { facts: kept, catalogues: budgets, overflow };
}

/** Whether `candidate` should replace `held` of the same identity: a statement over an estimate, then the newer. */
function preferred(candidate: CapabilityFact, held: CapabilityFact): boolean {
  const candidateStated = (candidate.provenance ?? "stated") === "stated";
  const heldStated = (held.provenance ?? "stated") === "stated";
  if (candidateStated !== heldStated) return candidateStated;
  return candidate.observed_at > held.observed_at;
}
