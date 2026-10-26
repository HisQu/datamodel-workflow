import fs from "node:fs";
import path from "node:path";

import type { CapabilityFact, FactSource, FactSubject } from "../../protocol/messages.js";
import { readJsonFile, writeJsonFileAtomically } from "../../storage/atomicJsonFile.js";
import { factIdentity, factsOf, mergeFacts, type FoundFact } from "./capabilityFacts.js";

const storeFormat = "dmw-connector-capability-facts/2";
/** The format before facts carried their provenance (2026-10-26). */
const earlierFormat = "dmw-connector-capability-facts/1";
const keptSources: ReadonlySet<FactSource> = new Set(["probed", "observed"]);
/**
 * The most observations one route keeps, the newest: they come from finished turns, one per
 * model a turn ran, so the file and a report's share of them stay bounded (R4-2).
 */
export const maximumObservationsPerRoute = 1000;
/** Formats of this file's family, safe to name in a log; anything else is not named. */
const knownFamily = /^dmw-connector-capability-facts\/[0-9]{1,4}$/;

interface StoredFacts {
  readonly format: typeof storeFormat | typeof earlierFormat;
  readonly facts: CapabilityFact[];
}

/**
 * Probed and observed facts of agents outlive a restart, in the connector's data folder
 * (CAP-1); GTA keeps those of API-key routes in its own cache. The `capabilities probe`
 * command and the running connector share the file, so every write reads it again first,
 * and the running connector notices another process's change.
 */
export class FactStore {
  private readonly filePath: string;
  private cached: { readonly modifiedAt: number; readonly facts: readonly CapabilityFact[] } | null = null;
  /** The file's time after this process's own last write, which `watch` does not report. */
  private ownWriteAt = 0;

  constructor(dataDirectory: string) {
    this.filePath = path.join(dataDirectory, "capability-facts.json");
  }

  facts(): readonly CapabilityFact[] {
    const modifiedAt = this.modifiedAt();
    if (this.cached?.modifiedAt !== modifiedAt) this.cached = { modifiedAt, facts: this.read() };
    return this.cached.facts;
  }

  probed(routeKind: FactSubject["route_kind"], routeId: string, found: readonly FoundFact[]): void {
    this.record(factsOf(routeKind, routeId, found, "probed"));
  }

  /**
   * What finished turns showed, such as the context window an agent reported; `true` when it
   * changed a fact. A value already stored costs no read of the file (after every turn).
   */
  observed(routeKind: FactSubject["route_kind"], routeId: string, found: readonly FoundFact[]): boolean {
    const facts = factsOf(routeKind, routeId, found, "observed");
    const stored = new Map(this.facts().map((fact) => [factIdentity(fact), fact]));
    const unchanged = facts.every((fact) => {
      const known = stored.get(factIdentity(fact));
      return known !== undefined && JSON.stringify(claimOf(known)) === JSON.stringify(claimOf(fact));
    });
    return !unchanged && this.record(facts);
  }

  /** Calls `listener` when another process changed the file, checking every `intervalMilliseconds`. */
  watch(listener: () => void, intervalMilliseconds: number): () => void {
    let known = this.modifiedAt();
    const timer = setInterval(() => {
      const current = this.modifiedAt();
      if (current === known) return;
      known = current;
      if (current !== this.ownWriteAt) listener();
    }, intervalMilliseconds);
    timer.unref();
    return () => { clearInterval(timer); };
  }

  private record(facts: readonly CapabilityFact[]): boolean {
    if (facts.length === 0 || this.unsupportedFormat() !== null) return false;
    const stored = this.read();
    const merged = boundedObservations(mergeFacts(stored, facts));
    const unchanged = JSON.stringify(merged.map(claimOf)) === JSON.stringify(stored.map(claimOf));
    if (unchanged) return false;
    writeJsonFileAtomically(this.filePath, { format: storeFormat, facts: merged } satisfies StoredFacts);
    this.cached = null;
    this.ownWriteAt = this.modifiedAt();
    return true;
  }

  /**
   * The format of a file this connector does not know, such as a newer connector's, in a
   * sanitized form; `null` when it reads the file (R3-8). Such a file is kept: none of its
   * facts is used and nothing is written to it, which blocks no turn.
   */
  unsupportedFormat(): string | null {
    return this.inspect().unsupported;
  }

  private read(): CapabilityFact[] {
    return this.inspect().facts;
  }

  private inspect(): { readonly facts: CapabilityFact[]; readonly unsupported: string | null } {
    try {
      const stored = readJsonFile(this.filePath) as Partial<StoredFacts> | undefined;
      const format: unknown = stored?.format;
      if (typeof format === "string" && format !== storeFormat && format !== earlierFormat) {
        return { facts: [], unsupported: knownFamily.test(format) ? format : "an unknown format" };
      }
      if (!Array.isArray(stored?.facts)) return { facts: [], unsupported: null };
      const facts = stored.facts.filter((fact) => keptSources.has(fact.source));
      return { facts: boundedObservations(format === earlierFormat ? fromEarlierFormat(facts) : facts), unsupported: null };
    } catch {
      // A damaged file is evidence lost, not a reason to stop: the facts are found again.
      return { facts: [], unsupported: null };
    }
  }

  private modifiedAt(): number {
    try {
      return fs.statSync(this.filePath).mtimeMs;
    } catch {
      return 0;
    }
  }
}

/**
 * The earlier format's facts as this one reads them. Its observed context windows of
 * agents came from this connector's `usage_update` observations, which ACP marks as
 * nobody's statement: a route-wide one (`model_id` `null`) would hold for every model, so
 * it is dropped; a model's own is kept as the estimate it was. Probes, other observations
 * and the host's overrides (never stored here) are untouched.
 */
function fromEarlierFormat(facts: readonly CapabilityFact[]): CapabilityFact[] {
  const isAgentWindow = (fact: CapabilityFact): boolean =>
    fact.source === "observed" && fact.key === "context_tokens" && fact.subject.route_kind === "agent";
  return facts
    .filter((fact) => !(isAgentWindow(fact) && fact.subject.model_id === null))
    .map((fact) => (isAgentWindow(fact) ? { ...fact, provenance: "estimate" } : fact));
}

/** Each route's newest `maximumObservationsPerRoute` observations; probes are kept as they are. */
function boundedObservations(facts: readonly CapabilityFact[]): CapabilityFact[] {
  const byRoute = new Map<string, CapabilityFact[]>();
  for (const fact of facts) {
    if (fact.source !== "observed") continue;
    const route = `${fact.subject.route_kind}:${fact.subject.route_id}`;
    const observations = byRoute.get(route) ?? [];
    observations.push(fact);
    byRoute.set(route, observations);
  }
  const dropped = new Set<CapabilityFact>();
  for (const observations of byRoute.values()) {
    if (observations.length <= maximumObservationsPerRoute) continue;
    const newestFirst = [...observations].sort((left, right) => (left.observed_at < right.observed_at ? 1 : left.observed_at > right.observed_at ? -1 : 0));
    for (const fact of newestFirst.slice(maximumObservationsPerRoute)) dropped.add(fact);
  }
  return dropped.size === 0 ? [...facts] : facts.filter((fact) => !dropped.has(fact));
}

/**
 * A repeated observation of the same value does not rewrite the file: compared without its
 * time, and in a fixed order, since the file is written with its keys sorted.
 */
function claimOf(fact: CapabilityFact): readonly unknown[] {
  return [factIdentity(fact), fact.value, fact.evidence, fact.provenance ?? "stated"];
}
