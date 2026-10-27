import { describe, expect, it } from "vitest";
import { sectionMarks } from "./sectionMarks";

describe("the section bar's marks (F22)", () => {
  it("fills one section without a split", () => {
    const marks = sectionMarks("/threads/t1#4", null, "main");
    expect(marks.get("threads")).toEqual({ left: true, right: false, active: true });
    expect(marks.get("sources")).toEqual({ left: false, right: false, active: false });
  });

  it("fills both open sections and marks the active pane's", () => {
    const marks = sectionMarks("/documents/d1@v1", "/threads/t1?x=1", "side");
    expect(marks.get("sources")).toEqual({ left: true, right: false, active: false });
    expect(marks.get("threads")).toEqual({ left: false, right: true, active: true });
  });

  it("shows both letters when the panes show the same section", () => {
    const marks = sectionMarks("/threads/a", "/threads/b", "main");
    expect(marks.get("threads")).toEqual({ left: true, right: true, active: true });
  });
});
