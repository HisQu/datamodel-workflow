import { describe, expect, it } from "vitest";
import { subjectRoute, translateLegacyLink } from "./legacyLinks";

const at = (path: string) => {
  const url = new URL(path, "http://app.invalid");
  return { pathname: url.pathname, search: url.search, hash: url.hash };
};

describe("old links that named two pages (WA-10, F90)", () => {
  it("opens the split view's second page beside the first, keeping the first's query and fragment", () => {
    expect(translateLegacyLink(at("/threads/t?unit=t1&split=%2Fsources%2Fd1%3Fversion%3D2#12"))).toEqual({
      kind: "pair",
      main: "/threads/t?unit=t1#12",
      side: "/sources/d1?version=2",
    });
    // leaves addresses of one page alone.
    expect(translateLegacyLink(at("/documents/d1@v1?x=1#2"))).toBeNull();
    // puts the Thread beside a document, keeping the pinned version and the segment.
    expect(translateLegacyLink(at("/documents/d1@v1?beside=thread&thread=t7#chapter.2"))).toEqual({
      kind: "pair",
      main: "/documents/d1@v1#chapter.2",
      side: "/threads/t7",
    });
    // puts the ontology route beside a page, with the term it showed.
    expect(
      translateLegacyLink(
        at("/threads/t1?beside=ontology&ontologyVersion=c9&term=https%3A%2F%2Fx.org%2FT&pane=relations#12"),
      ),
    ).toEqual({
      kind: "pair",
      main: "/threads/t1#12",
      side: "/data-model/c9/terms/https%3A%2F%2Fx.org%2FT?pane=relations",
    });
    // asks the server for a Thread's subject, keeping the entry anchor.
    expect(translateLegacyLink(at("/threads/t1?beside=source#4"))).toEqual({
      kind: "subjectOfThread",
      main: "/threads/t1#4",
      threadId: "t1",
    });
    expect(subjectRoute("d1@v1#chapter.2")).toBe("/documents/d1@v1#chapter.2");
    expect(subjectRoute(null)).toBeNull();
    // keeps a `split` the address already has.
    expect(translateLegacyLink(at("/threads/t1?beside=source&split=%2Fworkflows"))).toEqual({
      kind: "pair",
      main: "/threads/t1",
      side: "/workflows",
    });
  });

  it("opens no page from a `split` outside the app, and never a third one", () => {
    expect(translateLegacyLink(at("/threads/t?split=https%3A%2F%2Fexample.org"))).toEqual({
      kind: "pair",
      main: "/threads/t",
      side: null,
    });
    expect(translateLegacyLink(at(`/threads/t?split=${encodeURIComponent("/reviews?split=/data")}`))).toEqual({
      kind: "pair",
      main: "/threads/t",
      side: "/reviews",
    });
  });

  it("survives a malformed Thread address", () => {
    expect(() => translateLegacyLink(at("/threads/%E0%A4%A?beside=source#4"))).not.toThrow();
  });
});
