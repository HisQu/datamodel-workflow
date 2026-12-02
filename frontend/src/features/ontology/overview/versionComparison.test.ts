import { describe, expect, it } from "vitest";
import type { ListedProjectItem } from "../../../api/content/authoring/processAuthoringApi";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import { changedItems, compareModules, compareVersions, itemsByKind, pinnedRepositories, releaseMoved } from "./versionComparison";

const item = (itemId: string, kind: ListedProjectItem["kind"], blob: string, name = itemId): ListedProjectItem => ({ itemId, kind, name, reference: `${itemId}@${blob}` });
const module = (itemId: string, blob: string, release: string | null): OntologyModule => ({
  reference: `${itemId}@${blob}`,
  itemId,
  name: `Harbour ${itemId}`,
  graph: "model",
  core: false,
  library: null,
  release,
  upstream: null,
});

describe("what a version holds against the version before (issue #247)", () => {
  it("marks each item added, changed, unchanged or removed by its exact version", () => {
    const before = [item("quay", "workflow", "a"), item("pier", "prompt", "a"), item("dock", "artifact", "a")];
    const now = [item("quay", "workflow", "b"), item("pier", "prompt", "a"), item("buoy", "skill", "a")];

    expect(compareVersions(now, before).map(({ change, current }) => [change, current.itemId])).toEqual([
      ["changed", "quay"],
      ["unchanged", "pier"],
      ["added", "buoy"],
      ["removed", "dock"],
    ]);
  });

  it("compares nothing for a version with none listed before it", () => {
    expect(compareVersions([item("quay", "workflow", "a")], null)).toEqual([{ change: "unchanged", current: item("quay", "workflow", "a"), previous: null }]);
  });

  it("lists changed items without the modules, which the overview compares on their own", () => {
    const before = [item("harbour-core", "ontology_module", "a"), item("quay", "workflow", "a")];
    const now = [item("harbour-core", "ontology_module", "b"), item("quay", "workflow", "b")];

    expect(changedItems(now, before).map(({ current }) => current.itemId)).toEqual(["quay"]);
    expect(itemsByKind(now).map(([kind]) => kind)).toEqual(["workflow"]);
  });

  it("shows a module's release as moved only when its own file names another one", () => {
    const [moved] = compareVersions([module("harbour-core", "b", "0.8.1")], [module("harbour-core", "a", "0.8.0")]);
    const [edited] = compareVersions([module("harbour-extension", "b", "1.0.0")], [module("harbour-extension", "a", "1.0.0")]);

    expect(moved !== undefined && releaseMoved(moved)).toBe(true);
    expect(edited !== undefined && releaseMoved(edited)).toBe(false);
  });

  it("marks a module changed when only its pin moved to another upstream commit", () => {
    const pinned = (commit: string): OntologyModule => ({
      ...module("harbour-core", "a", "0.8.0"),
      upstream: { repository: "https://example.invalid/harbour/ontology", commit, path: "src/core.ttl", licence: null, ref: null },
    });

    expect(compareModules([pinned("2".repeat(40))], [pinned("1".repeat(40))]).map(({ change }) => change)).toEqual(["changed"]);
    expect(compareModules([pinned("1".repeat(40))], [pinned("1".repeat(40))]).map(({ change }) => change)).toEqual(["unchanged"]);
  });

  it("offers each pinned repository once, with the branch all its pins follow and none where they differ", () => {
    const pin = (itemId: string, repository: string, ref: string | null): OntologyModule => ({
      ...module(itemId, "a", null),
      upstream: { repository, commit: "1".repeat(40), path: `src/${itemId}.ttl`, licence: null, ref },
    });
    const harbour = "https://example.invalid/harbour/ontology";
    const tides = "https://example.invalid/tides/ontology";

    expect(pinnedRepositories([module("own", "a", null), pin("core", harbour, "main"), pin("geo", harbour, "main"), pin("tide", tides, "main"), pin("moon", tides, null)])).toEqual([
      { repository: harbour, ref: "main" },
      { repository: tides, ref: null },
    ]);
  });
});
