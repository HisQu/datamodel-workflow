import type { GtaModelFacts } from "../../gta/gtaContract.js";
import { protocolTimestamp } from "../../protocol/identifiers.js";
import type { CapabilityFact, FactSource } from "../../protocol/messages.js";
import type { FoundFact } from "./capabilityFacts.js";
import { routeSubject } from "./capabilityFacts.js";

/** GTA's fact fields and the vocabulary keys they are reported as (capabilities.md CAP-5). */
const gtaFactKeys = {
  context_window_tokens: "context_tokens",
  max_output_tokens: "output_tokens",
  native_tool_calls: "native_tool_calls",
  thinking: "reasoning",
} as const satisfies Partial<Record<keyof GtaModelFacts, string>>;

/**
 * What GTA promises for every model of an API-key route: DMW's tools reach the model as
 * native tool calls where GTA's probe saw one, and as GTA's emulated tool calls otherwise
 * (ADR-0020), as an ACP agent reaches them over MCP.
 */
export const gtaRouteFacts: readonly FoundFact[] = [
  { modelId: null, key: "tools", value: true, evidence: "gta: tool calls run natively where probed, otherwise emulated" },
];

/**
 * GTA's facts about models, each with GTA's own source (`reported` by the listing, `probed`,
 * `observed`); an `unknown` fact is left out, since no evidence is unknown (CAP-1).
 */
export function gtaFacts(routeId: string, models: readonly GtaModelFacts[], listedAt: string): CapabilityFact[] {
  return models.flatMap((model) =>
    Object.entries(gtaFactKeys).flatMap(([field, key]): CapabilityFact[] => {
      const fact = model[field as keyof typeof gtaFactKeys];
      if (fact === undefined || fact.value === null || fact.value === undefined || fact.source === undefined || fact.source === "unknown") return [];
      return [{
        subject: routeSubject("api_key", routeId, model.model),
        key,
        value: fact.value,
        source: fact.source satisfies FactSource,
        observed_at: gtaTimestamp(fact.learned_at ?? listedAt),
        evidence: `gta: ${field}`,
        // GTA's facts are what the provider states: a listing, a probe, an overflow error's window.
        provenance: "stated",
      }];
    }),
  );
}

/** GTA writes Python ISO times (`+00:00`, microseconds); the protocol takes its own form. */
export function gtaTimestamp(value: string): string {
  return protocolTimestamp(new Date(value));
}
