import fs from "node:fs";
import path from "node:path";

import type { CapabilityFact, FactSource, FactSubject } from "../../protocol/messages.js";
import { readJsonFile, writeJsonFileAtomically } from "../../storage/atomicJsonFile.js";
import { factIdentity, factsOf, mergeFacts, type FoundFact } from "./capabilityFacts.js";

const storeFormat = "dmw-connector-capability-facts/2";
/** The format before facts carried their provenance (2026-10-26). */
const earlierFormat = "dmw-connector-capability-facts/1";
const keptSources: ReadonlySet<FactSource> = new Set(["probed", "observed"]);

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
    if (facts.length === 0) return false;
    const stored = this.read();
    const merged = mergeFacts(stored, facts);
    const unchanged = JSON.stringify(merged.map(claimOf)) === JSON.stringify(stored.map(claimOf));
    if (unchanged) return false;
    writeJsonFileAtomically(this.filePath, { format: storeFormat, facts: merged } satisfies StoredFacts);
    this.cached = null;
    this.ownWriteAt = this.modifiedAt();
    return true;
  }

  private read(): CapabilityFact[] {
    try {
      const stored = readJsonFile(this.filePath) as Partial<StoredFacts> | undefined;
      if (!Array.isArray(stored?.facts)) return [];
      const facts = stored.facts.filter((fact) => keptSources.has(fact.source));
      if (stored.format === storeFormat) return facts;
      return stored.format === earlierFormat ? fromEarlierFormat(facts) : [];
    } catch {
      // A damaged file is evidence lost, not a reason to stop: the facts are found again.
      return [];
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

/**
 * A repeated observation of the same value does not rewrite the file: compared without its
 * time, and in a fixed order, since the file is written with its keys sorted.
 */
function claimOf(fact: CapabilityFact): readonly unknown[] {
  return [factIdentity(fact), fact.value, fact.evidence, fact.provenance ?? "stated"];
}
