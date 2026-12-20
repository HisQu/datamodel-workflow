import { describe, expect, it } from "vitest";
import { addressesToSend, splitTyped, withAddresses } from "./emailAddresses";

// Spec: R3-4: an invitation goes to one or several addresses, typed or pasted at once.
describe("addresses typed into an invitation", () => {
  it("closes an address at a space, comma, semicolon or new line, and keeps the part still typed", () => {
    expect(splitTyped("gus@example.org, ida@example.org;\nolga@exa")).toEqual({
      closed: ["gus@example.org", "ida@example.org"],
      typing: "olga@exa",
    });
    expect(splitTyped("gus@example.org")).toEqual({ closed: [], typing: "gus@example.org" });
  });

  it("lists each address once, whatever its case", () => {
    expect(withAddresses(["gus@example.org"], ["Gus@Example.org", "ida@example.org", "ida@example.org"])).toEqual([
      "gus@example.org",
      "ida@example.org",
    ]);
  });

  it("sends the closed addresses and the one still being typed", () => {
    expect(addressesToSend(["gus@example.org"], " ida@example.org ")).toEqual(["gus@example.org", "ida@example.org"]);
    expect(addressesToSend(["gus@example.org"], "")).toEqual(["gus@example.org"]);
  });
});
