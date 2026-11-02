import { describe, expect, it } from "vitest";
import { shownHostOffer } from "./incomingHostOffers";

describe("the host offer's one confirmation (OW-09)", () => {
  it("is the link's offer, whether or not Take over is pressed, so it never shows twice", () => {
    expect(shownHostOffer("offer-from-link", false, "offer-from-link")).toBe("offer-from-link");
    expect(shownHostOffer("offer-from-link", true, "offer-from-link")).toBe("offer-from-link");
  });

  // Spec: the orchestrator's UI wording brief, item 1 (Johannes, 2 Nov: "all the noted down ones … fixed"): the
  // Run header's Take over only opened the offer card, whose own Take over accepted. One label, one effect: an
  // offer waiting for you shows its card at once, and the card's Take over is the only one.
  it("is the inbox's offer as soon as it waits, with no Take over pressed first", () => {
    expect(shownHostOffer(null, false, "offer-in-inbox")).toBe("offer-in-inbox");
    expect(shownHostOffer(null, false, null)).toBeNull();
  });
});
