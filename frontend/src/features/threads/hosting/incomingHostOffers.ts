import { useMemo, useSyncExternalStore } from "react";
import { isAbortError } from "../../../api/http/httpClient";
import type { IncomingHostOffer } from "../../../api/threads/threadDecoders";
import { listIncomingHostOffers } from "../../../api/threads/threadHostingApi";
import { reportUiError, toUiError, type UiError } from "../../../errors/uiError";
import { refusedSince } from "../../../projects/projectBelief";
import { useProjectList } from "../../../projects/projectContext";
import { numberRead } from "../../../projects/readOrder";

/**
 * Host offers made to the signed-in user (Q-60; `GET /host-offers`), for the inbox in the
 * Threads section and the badge on its tab. Offers are not entries, so nothing announces
 * them live: the inbox reads them while shown, again every minute and when the window gets
 * the focus back, and drops an offer at once when the user decides it here, it expires, or
 * the window learns that its project is refused (WA-15).
 */
export interface HostOfferInbox {
  readonly offers: readonly IncomingHostOffer[];
  /** The number, among the window's reads (`readOrder`), of the read that gave the offers. */
  readonly sentAt: number;
  /** Milliseconds since the epoch of the last read or check; `null` before the first. */
  readonly checkedAt: number | null;
  readonly error: UiError | null;
  /** The offer whose link the user followed last to a Run they can't open, new each time: its row is marked. */
  readonly addressed?: { readonly offerId: string };
}

export type HostOfferInboxEvent =
  | {
      readonly type: "read";
      readonly offers: readonly IncomingHostOffer[];
      readonly sentAt: number;
      readonly at: number;
    }
  | { readonly type: "readFailed"; readonly error: UiError }
  /** Time passed: offers past their expiry leave. */
  | { readonly type: "checked"; readonly at: number }
  | { readonly type: "addressed"; readonly offerId: string }
  /** Accepted or declined here. */
  | { readonly type: "decided"; readonly offerId: string };

export const EMPTY_HOST_OFFER_INBOX: HostOfferInbox = { offers: [], sentAt: 0, checkedAt: null, error: null };

export function hostOfferInboxAfter(inbox: HostOfferInbox, event: HostOfferInboxEvent): HostOfferInbox {
  switch (event.type) {
    case "read":
      return { ...inbox, offers: event.offers, sentAt: event.sentAt, checkedAt: event.at, error: null };
    case "readFailed":
      return { ...inbox, error: event.error };
    case "checked":
      return { ...inbox, checkedAt: event.at };
    case "addressed":
      return { ...inbox, addressed: { offerId: event.offerId } };
    case "decided":
      return { ...inbox, offers: inbox.offers.filter((offer) => offer.offerId !== event.offerId) };
  }
}

/** The offers that can still be accepted at the last check. */
export function openHostOffers(inbox: HostOfferInbox): readonly IncomingHostOffer[] {
  const checkedAt = inbox.checkedAt;
  return checkedAt === null ? [] : inbox.offers.filter((offer) => Date.parse(offer.expiresAt) > checkedAt);
}

// ------------------------------------------------------------------ the shared inbox

const CHECK_EVERY_MILLISECONDS = 60_000;

let inbox = EMPTY_HOST_OFFER_INBOX;
const listeners = new Set<() => void>();
let reading: AbortController | null = null;
let timer: ReturnType<typeof setInterval> | null = null;

function apply(event: HostOfferInboxEvent): void {
  inbox = hostOfferInboxAfter(inbox, event);
  for (const listener of listeners) {
    listener();
  }
}

/** Read the offers again, for example after accepting or declining one elsewhere. */
export function refreshHostOfferInbox(): void {
  reading?.abort();
  const controller = new AbortController();
  reading = controller;
  const sentAt = numberRead();
  listIncomingHostOffers(controller.signal).then(
    (offers) => {
      if (!controller.signal.aborted) {
        apply({ type: "read", offers, sentAt, at: Date.now() });
      }
    },
    (caught: unknown) => {
      if (controller.signal.aborted || isAbortError(caught)) {
        return;
      }
      const error = toUiError(caught);
      reportUiError(error);
      apply({ type: "readFailed", error });
    },
  );
}

/** The user followed the offer's link to a Run they can't open: the inbox marks its row, and may not have it yet. */
export function hostOfferAddressed(offerId: string): void {
  apply({ type: "addressed", offerId });
  refreshHostOfferInbox();
}

export function hostOfferDecided(offerId: string): void {
  apply({ type: "decided", offerId });
  // A read under way was asked before the decision and would bring the offer back.
  if (listeners.size > 0) refreshHostOfferInbox();
}

function check(): void {
  apply({ type: "checked", at: Date.now() });
  refreshHostOfferInbox();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  if (listeners.size === 1) {
    refreshHostOfferInbox();
    timer = setInterval(check, CHECK_EVERY_MILLISECONDS);
    window.addEventListener("focus", check);
  }
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) {
      // Nobody shows the inbox (signed out, or the shell left): forget it.
      reading?.abort();
      reading = null;
      if (timer !== null) clearInterval(timer);
      timer = null;
      window.removeEventListener("focus", check);
      inbox = EMPTY_HOST_OFFER_INBOX;
    }
  };
}

/** The inbox as last read, without the offers of projects refused since. */
export function useHostOfferInbox(): HostOfferInbox {
  const read = useSyncExternalStore(subscribe, () => inbox);
  const { believed } = useProjectList();
  return useMemo(
    () => ({ ...read, offers: read.offers.filter(({ projectId }) => !refusedSince(believed(projectId), read.sentAt)) }),
    [read, believed],
  );
}

/**
 * The one offer whose card shows (OW-09): the link's, else the one waiting in the inbox, at once. The card's Take
 * over accepts it, so a Run shows one Take over with one effect (UI wording brief, item 1). Pure.
 */
export function shownHostOffer(addressed: string | null, inbox: string | null): string | null {
  return addressed ?? inbox;
}

/** The offer whose card a Run's page shows (`shownHostOffer`): the one its address names, else one to you waiting for this Run. */
export function useShownHostOffer(threadId: string, addressed: string | null): string | null {
  const waiting =
    openHostOffers(useHostOfferInbox()).find(
      (candidate) => candidate.threadId === threadId && candidate.state === "pending",
    ) ?? null;
  return shownHostOffer(addressed, waiting?.offerId ?? null);
}
