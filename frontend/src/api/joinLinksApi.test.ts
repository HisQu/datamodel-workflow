import { describe, expect, it } from "vitest";
import { joinLinkAddress, secretFromFragment } from "./joinLinksApi";

describe("a join link's address (#192.2)", () => {
  it("carries the secret only in the fragment, which no server or referrer sees", () => {
    const address = new URL(joinLinkAddress("dmwj_fictional+/=", "https://dmw.example"));

    expect(`${address.origin}${address.pathname}${address.search}`).toBe("https://dmw.example/join");
    expect(secretFromFragment(address.hash)).toBe("dmwj_fictional+/=");
  });

  it("reads no secret from an address without one", () => {
    expect(secretFromFragment("")).toBe("");
    expect(secretFromFragment("#other=1")).toBe("");
  });
});
