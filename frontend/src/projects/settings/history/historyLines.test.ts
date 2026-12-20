import { describe, expect, it } from "vitest";
import type { PermissionEvent } from "../../../api/permissionHistoryApi";
import { historyLines, type HistoryLine } from "./historyLines";

const shape = (lines: readonly HistoryLine[]) =>
  lines.map((line) => (line.itemKinds === null ? "event" : "kindCurations"));

const CORA = { userId: "cora", displayName: "Cora Fictional" };
const BEN = { userId: "ben", displayName: "Ben Fictional" };

function event(
  id: string,
  change: PermissionEvent["change"],
  at: string,
  overrides: Partial<PermissionEvent> = {},
): PermissionEvent {
  return {
    eventId: id,
    change,
    person: CORA,
    role: null,
    itemKind: null,
    itemId: null,
    actor: CORA,
    at,
    reconstructed: false,
    rules: null,
    reason: null,
    group: null,
    curatedKinds: null,
    joinLinkId: null,
    newMembersJoinReaders: false,
    ...overrides,
  };
}

const grant = (id: string, kind: string, at = "2026-10-26T09:00:00Z", overrides: Partial<PermissionEvent> = {}) =>
  event(id, "curation_granted", at, { itemKind: kind, ...overrides });

describe("historyLines", () => {
  it("reads a project's creation as two lines: joining, and curating every kind", () => {
    const lines = historyLines([
      event("1", "membership_granted", "2026-10-26T09:00:00Z", { role: "project_administrator" }),
      grant("2", "ontology_module"),
      grant("3", "shapes"),
      grant("4", "knowledge_data", "2026-10-26T09:00:01Z"),
    ]);
    expect(shape(lines)).toEqual(["event", "kindCurations"]);
    expect(lines[1]?.itemKinds).toEqual(["ontology_module", "shapes", "knowledge_data"]);
  });

  it("keeps grants apart when the person, the actor, the time or the scope differs", () => {
    const lines = historyLines([
      grant("1", "ontology_module"),
      grant("2", "shapes", undefined, { person: BEN }),
      grant("3", "prompt", undefined, { person: BEN, actor: BEN }),
      grant("4", "step", "2026-10-26T09:05:00Z", { person: BEN, actor: BEN }),
      grant("5", "tool", "2026-10-26T09:05:00Z", { person: BEN, actor: BEN, itemId: "one-tool" }),
    ]);
    expect(shape(lines)).toEqual(["event", "event", "event", "event", "event"]);
    // leaves a single grant and rule changes as they are.
    {
      const rule = event("2", "project_settings_changed", "2026-10-26T09:00:00Z", {
        person: null,
        rules: { changed: ["merge_rules"], reason: "Fictional.", before: null, after: null, groupNamesThen: new Map() },
      });
      expect(shape(historyLines([grant("1", "tool"), rule]))).toEqual(["event", "event"]);
    }
  });
});
