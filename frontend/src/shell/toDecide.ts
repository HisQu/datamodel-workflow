import { requestsWaitingCount, useRequestsWaiting } from "../features/access";
import { openHostOffers, useHostOfferInbox } from "../features/threads";

/** What waits for the person to decide, by kind. */
export interface ToDecide {
  /** Host offers made to them, still open (Q-60). */
  readonly offers: number;
  /** Requests for access they may grant (PRV-180). */
  readonly requests: number;
}

/**
 * What waits for the person to decide in any project or none (F133), as the shell composes it from the modules that
 * own each kind, for the top bar's count.
 */
export function useToDecide(): ToDecide {
  return {
    offers: openHostOffers(useHostOfferInbox()).length,
    requests: requestsWaitingCount(useRequestsWaiting()),
  };
}
