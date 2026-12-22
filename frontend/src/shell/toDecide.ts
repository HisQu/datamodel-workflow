import { requestsWaitingCount, useRequestsWaiting } from "../features/access";
import { openHostOffers, useHostOfferInbox } from "../features/threads";
import type { SidebarSectionId } from "./appSections";

/** What waits for the person to decide, by kind. */
export interface ToDecide {
  /** Host offers made to them, still open (Q-60). */
  readonly offers: number;
  /** Requests for access they may grant (PRV-180). */
  readonly requests: number;
}

/**
 * What waits for the person to decide in any project or none (F133), as the shell composes it from the modules that
 * own each kind: the top bar's count, and whether the Runs sidebar shows outside a project.
 */
export function useToDecide(): ToDecide {
  return {
    offers: openHostOffers(useHostOfferInbox()).length,
    requests: requestsWaitingCount(useRequestsWaiting()),
  };
}

/**
 * Whether a tab outside every project shows this section's sidebar: only the Runs one, and only while something waits
 * for the person to decide, which belongs to no project (Q-60, PRV-180). Otherwise such a tab has none, as before.
 */
export function useSidebarOutsideProject(section: SidebarSectionId | null): boolean {
  const { offers, requests } = useToDecide();
  return section === "threads" && offers + requests > 0;
}
