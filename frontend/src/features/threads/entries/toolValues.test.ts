import { describe, expect, it } from "vitest";
import { formatDuration, PREVIEW_ITEMS, runDurationMilliseconds, valuePreview } from "./toolValues";

describe("valuePreview", () => {
  it("lists the first text units with their references and counts the rest", () => {
    const units = Array.from({ length: PREVIEW_ITEMS + 2 }, (_, index) => ({ unit: `doc@v#s${String(index)}`, text: `Fictional text ${String(index)}`, source_map: [] }));
    const preview = valuePreview("text_units", units);
    expect(preview).toMatchObject({ kind: "units", more: 2 });
    expect(preview.kind === "units" ? preview.units[0] : null).toEqual({ reference: "doc@v#s0", text: "Fictional text 0" });
  });

  it("names an item value by its reference, or none for an item a tool made", () => {
    expect(valuePreview("item", { ref: "item@v1", kind: "artifact", content: {} })).toEqual({ kind: "item", reference: "item@v1", itemKind: "artifact" });
    expect(valuePreview("item", { ref: null, kind: "artifact", content: {} })).toEqual({ kind: "item", reference: null, itemKind: "artifact" });
  });

  it("reads a check report as the review's check run, with the change set to open", () => {
    const report = {
      status: "fail",
      change_set_id: "change-set-1",
      check_run_id: "check-run-1",
      results: [
        {
          check_id: "shapes-1",
          kind: "shapes",
          status: "fail",
          summary: "1 violation",
          findings: [{ message: "A fictional benefice names no diocese.", severity: "violation", focus: null, rule: null }],
        },
      ],
    };
    const preview = valuePreview("check_report", report);
    expect(preview).toMatchObject({ kind: "checks", changeSetId: "change-set-1", run: { checkRunId: "check-run-1", status: "fail" } });
    expect(preview.kind === "checks" ? preview.run.results[0]?.findingMessages : null).toEqual(["A fictional benefice names no diocese."]);
  });

  it("shows text as it is and leaves other kinds to their JSON", () => {
    expect(valuePreview("text", "Fictional")).toEqual({ kind: "text", text: "Fictional" });
    expect(valuePreview("check_report", { status: "pass" })).toEqual({ kind: "none" });
    expect(valuePreview("text_units", "not a list")).toEqual({ kind: "none" });
  });
});

describe("run duration", () => {
  it("is the time between start and finish, or null when unknown", () => {
    expect(runDurationMilliseconds("2026-10-20T09:00:00.080Z", "2026-10-20T09:00:01.200Z")).toBe(1120);
    expect(runDurationMilliseconds(null, "2026-10-20T09:00:01.200Z")).toBeNull();
    expect(runDurationMilliseconds("2026-10-20T09:00:02Z", "2026-10-20T09:00:01Z")).toBeNull();
  });

  it("reads in milliseconds, seconds or minutes", () => {
    expect(formatDuration(850, "en")).toBe("850 ms");
    expect(formatDuration(1120, "en")).toBe("1.1 sec");
    expect(formatDuration(125_000, "en")).toBe("2 min 5 sec");
  });
});
