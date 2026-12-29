import { describe, expect, it } from "vitest";
import { decodeIncomingHostOffers, type IncomingHostOffer } from "../../../api/threads/threadDecoders";
import { EMPTY_HOST_OFFER_INBOX, hostOfferInboxAfter, openHostOffers } from "./incomingHostOffers";

function offer(offerId: string, expiresAt: string): IncomingHostOffer {
  return {
    offerId,
    threadId: "0192f0c6-0000-7000-8000-00000000000a",
    fromUser: "0192f0c6-0000-7000-8000-0000000000a1",
    toUser: "0192f0c6-0000-7000-8000-0000000000b2",
    state: "pending",
    expiresAt,
    projectId: "0192f0c6-0000-7000-8000-0000000000p1",
    threadTitle: "Annotate the fictional entry",
    fromDisplayName: "Ada Fictional",
    takerRefusal: null,
    toDisplayName: "Bo Fictional",
  };
}

const NOON = Date.parse("2026-10-19T12:00:00Z");
const SOON = offer("soon", "2026-10-19T12:30:00Z");
const LATER = offer("later", "2026-10-20T12:00:00Z");

describe("the host offer inbox", () => {
  // Spec: threads.md, "Host offers (Q-60)": the title is null where the person can't open the Run.
  it("reads an offer without a title as one", () => {
    const served = {
      offer_id: "soon",
      thread_id: "run-1",
      from_user: "ada",
      to_user: "bo",
      state: "pending",
      expires_at: SOON.expiresAt,
      project_id: "project-a",
      thread_title: null,
      from_display_name: "Ada Fictional",
      to_display_name: "Bo Fictional",
      taker_refusal: null,
    };
    expect(decodeIncomingHostOffers([served])).toMatchObject([{ offerId: "soon", threadTitle: null }]);
    expect(() => decodeIncomingHostOffers([{ ...served, thread_title: 7 }])).toThrow();
  });

  it("drops an offer decided here at once, and one past its expiry at the next check", () => {
    const inbox = hostOfferInboxAfter(EMPTY_HOST_OFFER_INBOX, {
      type: "read",
      offers: [SOON, LATER],
      sentAt: 1,
      at: NOON,
    });
    expect(openHostOffers(hostOfferInboxAfter(inbox, { type: "decided", offerId: "later" }))).toEqual([SOON]);
    const anHourLater = hostOfferInboxAfter(inbox, { type: "checked", at: NOON + 3_600_000 });
    expect(openHostOffers(anHourLater)).toEqual([LATER]);
    // shows nothing before the first read, then the offers that can still be accepted.
    {
      expect(openHostOffers(EMPTY_HOST_OFFER_INBOX)).toEqual([]);
      const inbox = hostOfferInboxAfter(EMPTY_HOST_OFFER_INBOX, {
        type: "read",
        offers: [SOON, LATER],
        sentAt: 1,
        at: NOON,
      });
      expect(openHostOffers(inbox)).toEqual([SOON, LATER]);
    }
  });

  it("keeps the offers it has when a read fails, and a later read replaces them", () => {
    const inbox = hostOfferInboxAfter(EMPTY_HOST_OFFER_INBOX, { type: "read", offers: [LATER], sentAt: 1, at: NOON });
    const failed = hostOfferInboxAfter(inbox, { type: "readFailed", error: { kind: "serverUnreachable" } });
    expect(openHostOffers(failed)).toEqual([LATER]);
    expect(failed.error).not.toBeNull();
    const read = hostOfferInboxAfter(failed, { type: "read", offers: [], sentAt: 1, at: NOON + 1 });
    expect(openHostOffers(read)).toEqual([]);
    expect(read.error).toBeNull();
  });
});
