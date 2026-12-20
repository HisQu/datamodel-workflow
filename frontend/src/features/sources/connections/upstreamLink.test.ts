import { describe, expect, it } from "vitest";
import { upstreamLink } from "./upstreamLink";

describe("upstream link", () => {
  it("links nothing a browser should not open", () => {
    expect(upstreamLink("file:///srv/fictional/upstream")).toBeNull();
    expect(upstreamLink("/srv/fictional/upstream")).toBeNull();
    // Spec: F24, the card shows where the source comes from as a link.
    // links a public repository by its readable address.
    expect(upstreamLink("https://example.org/team/letters.git")).toEqual({
      href: "https://example.org/team/letters.git",
      label: "example.org/team/letters",
    });
  });
});
