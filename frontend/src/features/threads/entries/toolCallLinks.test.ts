import { describe, expect, it } from "vitest";
import { appPaths } from "../../../app/appPaths";
import { toolCall } from "./toolCallFixtures";
import { toolCallLinks } from "./toolCallLinks";

describe("generic recorded tool item links", () => {
  it("finds nested keys, deduplicates them and uses app routes", () => {
    const { payload } = toolCall(1, { arguments: { change_set_id: "fictional-change" }, result_summary: { nested: [{ change_set_id: "fictional-change", output_entry: 12, memory_id: "fictional-memory" }] } });
    expect(toolCallLinks(payload, "fictional-thread")).toEqual([
      { label: "fictional-change", href: appPaths.review("fictional-change") },
      { label: "#12", href: appPaths.thread("fictional-thread", 12) },
      { label: "fictional-memory", href: appPaths.memories() },
    ]);
  });
  it("ignores invalid values and entry links without a thread", () => {
    const { payload } = toolCall(1, { arguments: { change_set_id: 4, output_entry: 0, memory_id: null }, result_summary: { output_entry: 12 } });
    expect(toolCallLinks(payload, undefined)).toEqual([]);
  });
});
