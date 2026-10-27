import { describe, expect, it } from "vitest";
import { defaultSidePath, isAppPath, mainPathOf, sidePathOf, splitAddress } from "./workspaceAddress";

describe("the split view's address", () => {
  it("reads the side page from `split`", () => {
    expect(sidePathOf("?unit=t1&split=%2Fsources%2Fd1%3Fversion%3D2")).toBe("/sources/d1?version=2");
    expect(sidePathOf("?unit=t1")).toBeNull();
  });

  it("accepts only paths of this app", () => {
    expect(isAppPath("/ontology")).toBe(true);
    expect(isAppPath("//example.org/x")).toBe(false);
    expect(isAppPath("/\\example.org")).toBe(false);
    expect(isAppPath("https://example.org")).toBe(false);
    expect(isAppPath("javascript:alert(1)")).toBe(false);
    expect(isAppPath("/x\ny")).toBe(false);
    expect(sidePathOf("?split=https%3A%2F%2Fexample.org")).toBeNull();
  });

  it("never opens a third page", () => {
    expect(sidePathOf(`?split=${encodeURIComponent("/reviews?split=/data")}`)).toBe("/reviews");
  });

  it("keeps the main page's own query and fragment", () => {
    expect(mainPathOf({ pathname: "/threads/t", search: "?split=%2Fdata&beside=source", hash: "#12" })).toBe("/threads/t?beside=source#12");
    expect(splitAddress("/threads/t?beside=source#12", "/data")).toBe("/threads/t?beside=source&split=%2Fdata#12");
    expect(splitAddress("/threads/t?split=%2Fdata", null)).toBe("/threads/t");
  });

  it("opens the documents beside a page, the ontology beside the documents", () => {
    expect(defaultSidePath("/reviews/abc")).toBe("/documents");
    expect(defaultSidePath("/documents/d1")).toBe("/data-model");
  });
});
