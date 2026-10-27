import { PROTOCOL_VERSION } from "@agentclientprotocol/sdk";

import type { AgentProbeResult } from "./agentProbe.js";

/**
 * Whether an agent route can run DMW turns, as discovered at run time (provider-updates report
 * §4): never from a table of versions. `compatible` once the agent negotiated what the
 * connector needs; `incompatible` when it negotiated something the connector can't use;
 * `unknown` when nothing could establish either, such as a probe that timed out or has not run.
 * A failure is not proof of a missing feature, so it is `unknown`, not `incompatible`.
 */
export type AgentCompatibility =
  | { readonly state: "compatible" }
  | { readonly state: "incompatible"; readonly reason: string }
  | { readonly state: "unknown"; readonly reason: string };

/** The compatibility of a probed agent; `null` for one that is not installed (its install line says so). */
export function agentCompatibility(probe: AgentProbeResult | null): AgentCompatibility | null {
  if (probe === null) return { state: "unknown", reason: "Not checked yet." };
  switch (probe.kind) {
    case "not_installed":
      return null;
    case "failed":
      return { state: "unknown", reason: `It could not be checked: ${probe.detail}.` };
    case "initialized":
      // The one thing every DMW turn needs from an agent: the ACP version the connector's own SDK speaks.
      if (probe.acpProtocolVersion !== PROTOCOL_VERSION) {
        return { state: "incompatible", reason: `It speaks ACP version ${String(probe.acpProtocolVersion)}; this connector speaks version ${String(PROTOCOL_VERSION)}. A connector update may bring it.` };
      }
      return { state: "compatible" };
  }
}
