import { describe, expect, it } from "vitest";
import { pageAt, pageMapOf, pagesOfSpan, pdfPageUrl } from "./pageMap";

/** The fictional Fabelwerk chapter's map: PDF pages 30 to 32, printed 28 to 30. */
const METADATA = {
  pages: '[[31,"29",4120],[30,"28",0],[32,"",8000]]',
  source_url: "https://example.invalid/fabelwerk/geschaeftsbericht-2025.pdf",
};

describe("page map", () => {
  it("finds the page an offset falls on", () => {
    const pages = pageMapOf(METADATA) ?? [];
    expect(pageAt(pages, 0)?.label).toBe("28");
    expect(pageAt(pages, 4119)?.label).toBe("28");
    expect(pageAt(pages, 4120)?.label).toBe("29");
    expect(pageAt(pages, 99999)?.pdfPage).toBe(32);
    expect(pageAt(pageMapOf({ pages: '[[30,"28",10]]' }) ?? [], 3)).toBeNull();
    // reads the map in offset order.
    expect(pageMapOf(METADATA)?.map((page) => page.pdfPage)).toEqual([30, 31, 32]);
  });

  it("gives the first and last page of a span; its end is exclusive", () => {
    const pages = pageMapOf(METADATA) ?? [];
    expect(pagesOfSpan(pages, 4000, 4120)).toEqual({
      first: { pdfPage: 30, label: "28", offset: 0 },
      last: { pdfPage: 30, label: "28", offset: 0 },
    });
    expect(pagesOfSpan(pages, 4000, 4200)?.last.pdfPage).toBe(31);
  });

  it("has no map for missing, empty or malformed metadata", () => {
    expect(pageMapOf({})).toBeNull();
    expect(pageMapOf({ pages: "[]" })).toBeNull();
    expect(pageMapOf({ pages: "not json" })).toBeNull();
    expect(pageMapOf({ pages: '[[0,"1",0]]' })).toBeNull();
    expect(pageMapOf({ pages: "[[1,2,0]]" })).toBeNull();
  });

  it("links only web PDFs, at the PDF page", () => {
    expect(pdfPageUrl(METADATA.source_url, 30)).toBe(
      "https://example.invalid/fabelwerk/geschaeftsbericht-2025.pdf#page=30",
    );
    expect(pdfPageUrl("javascript:alert(1)", 3)).toBeNull();
    expect(pdfPageUrl(undefined, 3)).toBeNull();
  });
});
