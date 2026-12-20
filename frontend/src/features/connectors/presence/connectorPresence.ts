import type { ConnectorDownloads } from "../../../api/connectorReleasesApi";
import type { ListedConnector } from "../../../api/connectorsApi";
import { updateOffer, type UpdateOffer } from "../management/connectorUpdate";
import { pcConnectorsOf } from "../setup/setupProgress";
import { thisPcViewOf, type ThisPcMark } from "../thisPc/thisPc";

/**
 * What the top bar says about the person's connector (#229), apart from the server's readiness:
 * the PC this browser is on, as the Connectors page picks it (W-06), with that page's update
 * offer; where it isn't known which PC that is, whether any of theirs is connected. Without a
 * paired PC, nothing: the setup button leads there (F32). Pure.
 */
export type ConnectorPresence =
  | { readonly kind: "no_pc" }
  | { readonly kind: "this_pc"; readonly pc: ListedConnector; readonly update: UpdateOffer | null }
  | { readonly kind: "unknown_pc"; readonly anyOnline: boolean };

export type PresenceStatus = "connected" | "outdated" | "offline";

export function connectorPresenceOf(
  connectors: readonly ListedConnector[],
  mark: ThisPcMark,
  offered: ConnectorDownloads | null,
): ConnectorPresence {
  const view = thisPcViewOf(pcConnectorsOf(connectors), mark);
  if (view.kind === "no_pc") return { kind: "no_pc" };
  if (view.kind === "this_pc") return { kind: "this_pc", pc: view.pc, update: updateOffer(view.pc, offered) };
  return { kind: "unknown_pc", anyOnline: view.pcs.some((pc) => pc.status.online) };
}

export function presenceStatusOf(presence: Exclude<ConnectorPresence, { kind: "no_pc" }>): PresenceStatus {
  if (presence.kind === "unknown_pc") return presence.anyOnline ? "connected" : "offline";
  if (presence.update !== null) return "outdated";
  return presence.pc.status.online ? "connected" : "offline";
}
