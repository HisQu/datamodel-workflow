import fs from "node:fs";
import path from "node:path";

import type { CapabilityFact, FactSource, FactSubject } from "../../protocol/messages.js";
import { readJsonFile, writeJsonFileAtomically } from "../../storage/atomicJsonFile.js";
import { factsOf, mergeFacts, type FoundFact } from "./capabilityFacts.js";

const storeFormat = "dmw-connector-capability-facts/1";
const keptSources: ReadonlySet<FactSource> = new Set(["probed", "observed"]);

interface StoredFacts {
  readonly format: typeof storeFormat;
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

  /** Calls `listener` when another process changed the file, checking every `intervalMilliseconds`. */
  watch(listener: () => void, intervalMilliseconds: number): () => void {
    let known = this.modifiedAt();
    const timer = setInterval(() => {
      const current = this.modifiedAt();
      if (current === known) return;
      known = current;
      listener();
    }, intervalMilliseconds);
    timer.unref();
    return () => { clearInterval(timer); };
  }

  private record(facts: readonly CapabilityFact[]): void {
    if (facts.length === 0) return;
    const stored = this.read();
    const merged = mergeFacts(stored, facts);
    const unchanged = JSON.stringify(merged.map(withoutTime)) === JSON.stringify(stored.map(withoutTime));
    if (unchanged) return;
    writeJsonFileAtomically(this.filePath, { format: storeFormat, facts: merged } satisfies StoredFacts);
    this.cached = null;
  }

  private read(): CapabilityFact[] {
    try {
      const stored = readJsonFile(this.filePath) as Partial<StoredFacts> | undefined;
      if (stored?.format !== storeFormat || !Array.isArray(stored.facts)) return [];
      return stored.facts.filter((fact) => keptSources.has(fact.source));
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

/** A repeated observation of the same value does not rewrite the file. */
function withoutTime(fact: CapabilityFact): Omit<CapabilityFact, "observed_at"> {
  const { observed_at: _observedAt, ...rest } = fact;
  return rest;
}
