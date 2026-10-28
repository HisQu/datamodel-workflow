import { describe, expect, it } from "vitest";
import { shownHostOffer } from "./incomingHostOffers";

describe("the host offer's one confirmation (OW-09)", () => {
  it("is the link's offer, whether or not Take over is pressed, so it never shows twice", () => {
    expect(shownHostOffer("offer-from-link", false, "offer-from-link")).toBe("offer-from-link");
    expect(shownHostOffer("offer-from-link", true, "offer-from-link")).toBe("offer-from-link");
  });

  it("is the inbox's offer once Take over is pressed, and none before", () => {
    expect(shownHostOffer(null, false, "offer-in-inbox")).toBeNull();
    expect(shownHostOffer(null, true, "offer-in-inbox")).toBe("offer-in-inbox");
    expect(shownHostOffer(null, true, null)).toBeNull();
  });
});
