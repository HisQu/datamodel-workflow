import type { ApiSchema } from "../apiSchema";
import { jsonBody, requestJson } from "../http/httpClient";
import { readThreadEntry, type ThreadEntry, type ThreadSettings } from "./liveMessages";
import { completeSettings } from "./threadsApi";
import {
  decodeHostOffer,
  decodeHostOffers,
  decodeIncomingHostOffers,
  decodeThreadOverview,
  type HostOffer,
  type IncomingHostOffer,
  type ThreadOverview,
} from "./threadDecoders";

/**
 * Hosting a Thread (threads.md T-8, T-9): attach and detach the host's connector, close and
 * reopen, and hand-off by passing the host role or offering a fork. Module C checks who may;
 * routes: `server/src/dmw/api/routes/threads/hosting.py`.
 */

function threadPath(threadId: string, rest: string): `/${string}` {
  return `/threads/${encodeURIComponent(threadId)}${rest}`;
}

function hostingAction(threadId: string, action: "detach" | "close" | "reopen"): Promise<ThreadOverview> {
  return requestJson({ method: "POST", path: threadPath(threadId, `/${action}`), decodeResponse: decodeThreadOverview });
}

/** Make the Thread live on one of the host's online connectors. */
export function attachConnector(threadId: string, connectorId: string): Promise<ThreadOverview> {
  const body = { connector_id: connectorId } satisfies ApiSchema<"AttachBody">;
  return requestJson({ method: "POST", path: threadPath(threadId, "/attach"), body: jsonBody(body), decodeResponse: decodeThreadOverview });
}

export const detachConnector = (threadId: string) => hostingAction(threadId, "detach");
export const closeThread = (threadId: string) => hostingAction(threadId, "close");
export const reopenThread = (threadId: string) => hostingAction(threadId, "reopen");

export function offerHostRole(threadId: string, toUser: string): Promise<HostOffer> {
  const body = { to_user: toUser } satisfies ApiSchema<"HostOfferRequestBody">;
  return requestJson({ method: "POST", path: threadPath(threadId, "/host-offers"), body: jsonBody(body), decodeResponse: decodeHostOffer });
}

/** What waits for the signed-in user to decide: offers made to them, requests for their role; oldest first. */
export function listIncomingHostOffers(signal?: AbortSignal): Promise<readonly IncomingHostOffer[]> {
  return requestJson({ method: "GET", path: "/host-offers", signal, decodeResponse: decodeIncomingHostOffers });
}

/** The caller's own open offers and requests in a Thread, to withdraw one after a reload. */
export function listThreadHostOffers(threadId: string, signal?: AbortSignal): Promise<readonly HostOffer[]> {
  return requestJson({ method: "GET", path: threadPath(threadId, "/host-offers"), signal, decodeResponse: decodeHostOffers });
}

/** Take the host role with one of the user's online connectors; conditional on the log. */
export function acceptHostOffer(offerId: string, connectorId: string, expectedLastEntryNumber: number): Promise<ThreadOverview> {
  const body = {
    connector_id: connectorId,
    expected_last_entry_number: expectedLastEntryNumber,
  } satisfies ApiSchema<"AcceptHostOfferBody">;
  return requestJson({
    method: "POST",
    path: `/host-offers/${encodeURIComponent(offerId)}/accept`,
    body: jsonBody(body),
    decodeResponse: decodeThreadOverview,
  });
}

/**
 * Ask the host for their role (F55, Take over), to run the Thread on one of the user's online
 * connectors with `settings`, which the server sets as the new host's once approved.
 */
export function requestHostRole(threadId: string, connectorId: string, settings: ThreadSettings): Promise<HostOffer> {
  const body = { connector_id: connectorId, settings: completeSettings(settings) } satisfies ApiSchema<"HostRequestBody">;
  return requestJson({ method: "POST", path: threadPath(threadId, "/host-requests"), body: jsonBody(body), decodeResponse: decodeHostOffer });
}

/** The host approves a request for their role: the asker takes it over; conditional on the log. */
export function approveHostRequest(offerId: string, expectedLastEntryNumber: number): Promise<ThreadOverview> {
  const body = { expected_last_entry_number: expectedLastEntryNumber } satisfies ApiSchema<"ApproveHostRequestBody">;
  return requestJson({ method: "POST", path: `/host-offers/${encodeURIComponent(offerId)}/approve`, body: jsonBody(body), decodeResponse: decodeThreadOverview });
}

/** Decline an offer made to the user, or a request for their role. */
export function declineHostOffer(offerId: string): Promise<HostOffer> {
  return requestJson({ method: "POST", path: `/host-offers/${encodeURIComponent(offerId)}/decline`, decodeResponse: decodeHostOffer });
}

/** Withdraw the user's own offer or request. */
export function withdrawHostOffer(offerId: string): Promise<HostOffer> {
  return requestJson({ method: "POST", path: `/host-offers/${encodeURIComponent(offerId)}/withdraw`, decodeResponse: decodeHostOffer });
}

/** Offer a participant to fork at an entry; appends `fork_offered`. */
export function offerFork(threadId: string, toUser: string, atEntry: number): Promise<ThreadEntry> {
  const body = { to_user: toUser, at_entry: atEntry } satisfies ApiSchema<"ForkOfferRequestBody">;
  return requestJson({ method: "POST", path: threadPath(threadId, "/fork-offers"), body: jsonBody(body), decodeResponse: readThreadEntry });
}

/** Fork at the offered entry in one action; the new Thread names the offer. */
export function acceptForkOffer(threadId: string, offerEntry: number, title: string, clientRequestId: string): Promise<ThreadOverview> {
  const body = { title, client_request_id: clientRequestId } satisfies ApiSchema<"AcceptForkOfferBody">;
  return requestJson({
    method: "POST",
    path: threadPath(threadId, `/fork-offers/${String(offerEntry)}/accept`),
    body: jsonBody(body),
    decodeResponse: decodeThreadOverview,
  });
}
