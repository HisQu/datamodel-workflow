import { describe, expect, it } from "vitest";
import type { PanelLine } from "../../../api/access/accessModel";
import { panelRows } from "./panelRows";

function line(
  permission: PanelLine["grant"]["permission"],
  allowed: boolean,
  options: Partial<PanelLine> & { kind?: string } = {},
): PanelLine {
  return {
    grant: { permission, itemKind: options.kind ?? null },
    allowed,
    allowedBy: null,
    refusal: allowed ? null : { block: null, missing: { permission, itemKind: options.kind ?? null } },
    sources: [],
    withIt: [],
    ...options,
  };
}

const HISTORIANS = { groupId: "historians", path: ["historians", "students"], here: false };

// Spec: redesign R3-2 "The access panel": one row per permission, ✓ with the groups and paths
// that give it, – with the groups that have it; Curate lists its kinds and what it doesn't cover.
describe("the access panel's rows", () => {
  it("shows Curate once, with the kinds it covers and how many it doesn't", () => {
    const rows = panelRows([
      line("view", true, { sources: [HISTORIANS] }),
      line("curate", true, { kind: "artifact", sources: [HISTORIANS] }),
      line("curate", false, { kind: "competency_question", withIt: ["reviewers"] }),
      line("curate", true, { kind: "capability_overrides", sources: [HISTORIANS] }),
    ]);
    expect(rows.map((row) => row.permission)).toEqual(["view", "curate"]);
    expect(rows[1]).toMatchObject({
      allowed: true,
      kinds: ["artifact", "capability_overrides"],
      otherKinds: 1,
      sources: [HISTORIANS],
    });
    // names every group that would give Curate when no kind is covered.
    {
      const rows = panelRows([
        line("curate", false, { kind: "artifact", withIt: ["curators"] }),
        line("curate", false, { kind: "competency_question", withIt: ["curators", "reviewers"] }),
      ]);
      expect(rows).toEqual([
        expect.objectContaining({ permission: "curate", allowed: false, kinds: [], withIt: ["curators", "reviewers"] }),
      ]);
    }
  });

  it("keeps a block as the reason for a line nobody could hold", () => {
    const rows = panelRows([line("delete_project", false, { refusal: { block: "dmw_core", missing: null } })]);
    expect(rows[0]).toMatchObject({ allowed: false, block: "dmw_core" });
  });
});
