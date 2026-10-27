import { describe, expect, it } from "vitest";
import { subjectRoute, translateLegacyLink } from "./legacyLinks";

const at = (path: string) => {
  const url = new URL(path, "http://app.invalid");
  return { pathname: url.pathname, search: url.search, hash: url.hash };
};

describe("old beside links (WA-10)", () => {
  it("leaves addresses without `beside` alone", () => {
    expect(translateLegacyLink(at("/documents/d1@v1?x=1#2"))).toBeNull();
  });

  it("puts the Thread beside a document, keeping the pinned version and the segment", () => {
    expect(translateLegacyLink(at("/documents/d1@v1?beside=thread&thread=t7#chapter.2"))).toEqual({
      kind: "pair",
      main: "/documents/d1@v1#chapter.2",
      side: "/threads/t7",
    });
  });

  it("puts the ontology route beside a page, with the term it showed", () => {
    expect(translateLegacyLink(at("/threads/t1?beside=ontology&ontologyVersion=c9&term=https%3A%2F%2Fx.org%2FT&pane=relations#12"))).toEqual({
      kind: "pair",
      main: "/threads/t1#12",
      side: "/data-model/c9/terms/https%3A%2F%2Fx.org%2FT?pane=relations",
    });
  });

  it("asks the server for a Thread's subject, keeping the entry anchor", () => {
    expect(translateLegacyLink(at("/threads/t1?beside=source#4"))).toEqual({ kind: "subjectOfThread", main: "/threads/t1#4", threadId: "t1" });
    expect(subjectRoute("d1@v1#chapter.2")).toBe("/documents/d1@v1#chapter.2");
    expect(subjectRoute(null)).toBeNull();
  });

  it("survives a malformed Thread address", () => {
    expect(() => translateLegacyLink(at("/threads/%E0%A4%A?beside=source#4"))).not.toThrow();
  });

  it("keeps a `split` the address already has", () => {
    expect(translateLegacyLink(at("/threads/t1?beside=source&split=%2Fworkflows"))).toEqual({ kind: "pair", main: "/threads/t1", side: "/workflows" });
  });
});
