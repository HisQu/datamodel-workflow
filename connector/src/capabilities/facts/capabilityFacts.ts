import type { CapabilityFact, FactProvenance, FactSource, FactSubject, FactValue } from "../../protocol/messages.js";
import { protocolTimestamp } from "../../protocol/identifiers.js";

/**
 * Facts about routes and models, each with its source, time and evidence (capabilities.md
 * CAP-1). The connector only collects them; the server resolves them (CAP-3).
 */

/** A fact a source found, before it is tied to a route: `modelId` `null` is the whole route. */
export interface FoundFact {
  readonly modelId: string | null;
  readonly key: string;
  readonly value: FactValue;
  readonly evidence: string;
  /** `estimate`: a hint the server shows and never decides with (D17); omitted is stated. */
  readonly provenance?: FactProvenance;
}

export function routeSubject(routeKind: FactSubject["route_kind"], routeId: string, modelId: string | null): FactSubject {
  return { route_kind: routeKind, route_id: routeId, model_id: modelId };
}

export function factsOf(
  routeKind: FactSubject["route_kind"],
  routeId: string,
  found: readonly FoundFact[],
  source: FactSource,
  observedAt: string = protocolTimestamp(),
): CapabilityFact[] {
  return found.map((fact) => ({
    subject: routeSubject(routeKind, routeId, fact.modelId),
    key: fact.key,
    value: fact.value,
    source,
    observed_at: observedAt,
    evidence: fact.evidence,
    // Always sent: a server reads an observed context window without it as an estimate (R3-1).
    provenance: fact.provenance ?? "stated",
  }));
}

/** Facts are the same claim when subject, key and source agree; the later one replaces it. */
export function factIdentity(fact: CapabilityFact): string {
  const subject = fact.subject;
  return JSON.stringify([subject.route_kind, subject.route_id, subject.model_id, fact.key, fact.source]);
}

/** `later` replaces facts of `earlier` with the same identity. */
export function mergeFacts(earlier: readonly CapabilityFact[], later: readonly CapabilityFact[]): CapabilityFact[] {
  const merged = new Map<string, CapabilityFact>();
  for (const fact of [...earlier, ...later]) merged.set(factIdentity(fact), fact);
  return [...merged.values()];
}

/** Glob with `*` and `?` over the whole text, as host overrides name models. */
export function globMatches(pattern: string, text: string): boolean {
  const expression = pattern.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\?/g, ".");
  return new RegExp(`^${expression}$`, "s").test(text);
}
