import { describe, expect, it } from "vitest";
import { appPaths } from "../../../shared/routing/appPaths";
import { toolCall } from "./toolCallFixtures";
import { toolCallLinks } from "./toolCallLinks";

describe("generic recorded tool item links", () => {
  it("links named item and document results without tool-name cases", () => {
    const documentId = "11111111-1111-4111-8111-111111111111";
    const version = "a".repeat(40);
    const reference = `${documentId}@${version}`;
    const { payload } = toolCall(1, { tool: "fictional-tool", result_summary: { name: "Harbour skill", reference, kind: "skill" } });
    expect(toolCallLinks(payload, undefined)).toEqual([{ label: "Harbour skill", href: appPaths.item(reference), inThisRun: false }]);
    expect(toolCallLinks({ ...payload, result_summary: { name: "Harbour guide", reference: `${reference}#paragraph.1`, kind: "document" } }, undefined)).toEqual([
      { label: "Harbour guide", href: appPaths.sourceDocument({ documentId, version }, "paragraph.1"), inThisRun: false },
    ]);
  });

  it("finds nested keys, deduplicates them, uses app routes and tells this Run's entries from other pages (F164)", () => {
    const { payload } = toolCall(1, { arguments: { change_set_id: "fictional-change" }, result_summary: { nested: [{ change_set_id: "fictional-change", output_entry: 12, memory_id: "fictional-memory" }] } });
    expect(toolCallLinks(payload, "fictional-thread", "fictional-thread")).toEqual([
      { label: "fictional-change", href: appPaths.review("fictional-change"), inThisRun: false },
      { label: "#12", href: appPaths.thread("fictional-thread", 12), inThisRun: true },
    ]);
  });
  it("tells a fork's inherited call's output, an entry of the parent Run, from this Run's (Sol r1 S1)", () => {
    const { payload } = toolCall(1, { result_summary: { output_entry: 12 } });
    expect(toolCallLinks(payload, "fictional-parent", "fictional-fork")).toEqual([
      { label: "#12", href: appPaths.thread("fictional-parent", 12), inThisRun: false },
    ]);
  });
  it("ignores invalid values and entry links without a thread", () => {
    const { payload } = toolCall(1, { arguments: { change_set_id: 4, output_entry: 0, memory_id: null }, result_summary: { output_entry: 12 } });
    expect(toolCallLinks(payload, undefined)).toEqual([]);
  });
});
