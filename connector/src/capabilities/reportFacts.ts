import type { AgentReport, ApiRouteReport, CapabilityFact } from "../protocol/messages.js";
import { reportFactLimit } from "../protocol/validation.js";
import { reportedProblem } from "./reportedProblem.js";
import { factIdentity } from "./facts/capabilityFacts.js";

/** What became of one agent's catalogue rows in a report: counts only, never a row. */
export interface CatalogueBudget {
  readonly reported: number;
  /** Rows the protocol would refuse: left out. */
  readonly invalid: number;
  /** Valid rows left out because the report's fact limit was reached. */
  readonly overBudget: number;
}

/** One host override entry's facts, tied to its route (`agent:<id>`, `api_key:<id>`) and its place in the configuration. */
export interface RoutedOverride {
  readonly route: string;
  readonly entry: number;
  readonly key: string;
  readonly model: string;
  readonly facts: Iterable<CapabilityFact>;
}

/** An override entry that did not fit the report, with what it expanded to. */
export interface OverflowingOverride {
  readonly entry: number;
  readonly key: string;
  readonly model: string;
  readonly expanded: number;
  readonly omitted: number;
}

export interface AssembledFacts {
  readonly facts: CapabilityFact[];
  readonly catalogues: ReadonlyMap<string, CatalogueBudget>;
  /**
   * Per route, the host override entries whose facts did not all fit (R3-4, R4-3): such a
   * route cannot be reported truthfully, as a known negative would turn unknown.
   */
  readonly overflowingOverrides: ReadonlyMap<string, readonly OverflowingOverride[]>;
  /** Per route, its optional facts (observations, reports) left out: a diagnostic only (R4-2). */
  readonly omitted: ReadonlyMap<string, number>;
}

type Origin =
  | { readonly kind: "override"; readonly route: string; readonly override: RoutedOverride }
  | { readonly kind: "optional"; readonly route: string }
  | { readonly kind: "catalogue"; readonly agentId: string };

/**
 * The facts of one capability report within the protocol's limit, with one budget for the
 * whole report (R2-5). Every fact is checked first, so an invalid one never takes room
 * (R2-4). One claim per identity (route, model, key, source) is kept: a repeated
 * equivalent claim is dropped, otherwise a stated one wins over an estimate and a newer
 * one over an older (R3-2). The host's overrides are mandatory and come first; what of
 * them does not fit is named by entry (R4-3). Optional facts (stored observations and
 * probes, what agents and API routes report) come next, and what of them does not fit is
 * only counted per route (R4-2). The agents' catalogues share what is left in equal parts,
 * a smaller one passing its unused part on. Facts are taken by iteration, never spread
 * into a call (R3-5).
 */
export function assembleReportFacts(
  overrides: Iterable<RoutedOverride>,
  optional: Iterable<CapabilityFact>,
  catalogues: ReadonlyMap<string, Iterable<CapabilityFact>>,
  limit: number,
  isValid: (fact: CapabilityFact) => boolean,
): AssembledFacts {
  const winners = new Map<string, { fact: CapabilityFact; origin: Origin }>();
  const offer = (fact: CapabilityFact, origin: Origin): void => {
    const identity = factIdentity(fact);
    const held = winners.get(identity);
    if (held === undefined || preferred(fact, held.fact)) winners.set(identity, { fact, origin });
  };
  const expanded = new Map<RoutedOverride, number>();
  for (const override of overrides) {
    expanded.set(override, 0);
    for (const fact of override.facts) {
      if (!isValid(fact)) continue;
      expanded.set(override, (expanded.get(override) ?? 0) + 1);
      offer(fact, { kind: "override", route: override.route, override });
    }
  }
  for (const fact of optional) if (isValid(fact)) offer(fact, { kind: "optional", route: routeOf(fact) });
  const invalid = new Map<string, number>();
  for (const [agentId, facts] of catalogues) {
    invalid.set(agentId, 0);
    for (const fact of facts) {
      if (isValid(fact)) offer(fact, { kind: "catalogue", agentId });
      else invalid.set(agentId, (invalid.get(agentId) ?? 0) + 1);
    }
  }

  // Overrides were offered first, so they come first; then the optional facts.
  const kept: CapabilityFact[] = [];
  const omittedOverrides = new Map<RoutedOverride, number>();
  const omitted = new Map<string, number>();
  const ofCatalogue = new Map<string, CapabilityFact[]>([...catalogues.keys()].map((agentId) => [agentId, []]));
  for (const { fact, origin } of winners.values()) {
    if (origin.kind === "catalogue") ofCatalogue.get(origin.agentId)?.push(fact);
    else if (kept.length < limit) kept.push(fact);
    else if (origin.kind === "override") omittedOverrides.set(origin.override, (omittedOverrides.get(origin.override) ?? 0) + 1);
    else omitted.set(origin.route, (omitted.get(origin.route) ?? 0) + 1);
  }
  const overflowingOverrides = new Map<string, OverflowingOverride[]>();
  for (const [override, count] of omittedOverrides) {
    const entries = overflowingOverrides.get(override.route) ?? [];
    entries.push({ entry: override.entry, key: override.key, model: override.model, expanded: expanded.get(override) ?? 0, omitted: count });
    overflowingOverrides.set(override.route, entries);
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
  return { facts: kept, catalogues: budgets, overflowingOverrides, omitted };
}

function routeOf(fact: CapabilityFact): string {
  return `${fact.subject.route_kind}:${fact.subject.route_id}`;
}

/** Whether `candidate` should replace `held` of the same identity: a statement over an estimate, then the newer. */
function preferred(candidate: CapabilityFact, held: CapabilityFact): boolean {
  const candidateStated = (candidate.provenance ?? "stated") === "stated";
  const heldStated = (held.provenance ?? "stated") === "stated";
  if (candidateStated !== heldStated) return candidateStated;
  return candidate.observed_at > held.observed_at;
}

/**
 * What the report's shared limit did to a route. Its optional facts left out are counted
 * in `omitted_facts`, a diagnostic that never blocks (R4-2). If its own host overrides did
 * not all fit, a known negative would turn unknown, so the route is reported failed, as a
 * configuration problem that names each override entry, its key and model pattern and what
 * it expanded to (R3-4, R4-3).
 */
export function withBudget<T extends AgentReport | ApiRouteReport>(route: T, assembled: AssembledFacts, key: string, reportMessageId: string, details: Record<string, string>): T {
  const counted = { ...route, omitted_facts: assembled.omitted.get(key) ?? 0 };
  const overflowing = assembled.overflowingOverrides.get(key);
  if (overflowing === undefined || overflowing.length === 0) return counted;
  const problem = reportedProblem({ code: "configuration_invalid", detail: overflowDetail(overflowing) }, reportMessageId, details);
  return { ...counted, status: "failed", problem };
}

/** Names at most a few entries: owner-written keys and patterns, shortened, never a provider's rows. */
function overflowDetail(overflowing: readonly OverflowingOverride[]): string {
  const shown = overflowing.slice(0, 5).map(
    (override) => `entry ${String(override.entry)} (key ${shortened(override.key)}, model "${shortened(override.model)}"): ${String(override.expanded)} facts, ${String(override.omitted)} left out`,
  );
  const more = overflowing.length > shown.length ? `; and ${String(overflowing.length - shown.length)} more entries` : "";
  return `Its capability_overrides do not fit the report's limit of ${String(reportFactLimit)} facts, shared by every route of this PC: ${shown.join("; ")}${more}. Narrow these model patterns.`;
}

/** The owner's text without control characters, at most 60 of them. */
function shortened(text: string): string {
  let printable = "";
  for (const character of text) if (character >= " ") printable += character;
  return printable.length > 60 ? `${printable.slice(0, 59)}…` : printable;
}
