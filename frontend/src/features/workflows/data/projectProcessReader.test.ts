import { afterEach, describe, expect, it, vi } from "vitest";
import type { ListedItem } from "../../../api/content/processItemsApi";

const listing = new Map<string, ListedItem>([
  [
    "0192f0e2-bbbb-7000-8000-000000000010",
    { kind: "artifact", reference: "0192f0e2-bbbb-7000-8000-000000000010@d00d002", name: "Corpus description" },
  ],
  [
    "0192f0e2-bbbb-7000-8000-000000000011",
    { kind: "label_list", reference: "0192f0e2-bbbb-7000-8000-000000000011@d00d003", name: "Core labels" },
  ],
  [
    "0192f0e2-bbbb-7000-8000-000000000012",
    { kind: "competency_question", reference: "0192f0e2-bbbb-7000-8000-000000000012@d00d004", name: "Who petitioned?" },
  ],
]);

const readItemListing = vi.fn(() => Promise.resolve(listing));
const readRoleBindings = vi.fn((artifacts: readonly string[]) =>
  Promise.resolve({
    reference: artifacts[0] ?? null,
    roles: new Map(artifacts.map((artifact) => ["corpus_description", artifact.split("@")[0] ?? ""])),
  }),
);

vi.mock("../../../api/content/processItemsApi", () => ({
  readItemListing,
  readRoleBindings,
  readProcessItem: vi.fn(),
}));
vi.mock("../../../api/content/workflowsApi", () => ({ listWorkflows: vi.fn() }));
vi.mock("../../../api/content/authoring/stepCatalogueApi", () => ({ readStepCatalogue: vi.fn() }));

afterEach(() => {
  vi.clearAllMocks();
});

describe("projectProcessReader", () => {
  it("reads the project's item listing once for latest versions, role bindings and counts", async () => {
    const { projectProcessReader } = await import("./projectProcessReader");
    const reader = projectProcessReader("0192f0e2-dddd-7000-8000-000000000001", new AbortController().signal);
    const [latest, roles, counts] = await Promise.all([
      reader.findLatestItems(new Set(["0192f0e2-bbbb-7000-8000-000000000011"])),
      reader.findRoleBindings(),
      reader.countItemsByKind(),
    ]);
    expect([...latest.keys()]).toEqual(["0192f0e2-bbbb-7000-8000-000000000011"]);
    // Only artifacts can be the bindings.
    expect(readRoleBindings).toHaveBeenCalledWith(["0192f0e2-bbbb-7000-8000-000000000010@d00d002"], expect.anything());
    expect(roles.roles.get("corpus_description")).toBe("0192f0e2-bbbb-7000-8000-000000000010");
    expect(counts.get("competency_question")).toBe(1);
    expect(readItemListing).toHaveBeenCalledTimes(1);
  });

  it("reads nothing without a project", async () => {
    const { projectProcessReader } = await import("./projectProcessReader");
    const reader = projectProcessReader(null, new AbortController().signal);
    expect((await reader.findLatestItems(new Set(["0192f0e2-bbbb-7000-8000-000000000011"]))).size).toBe(0);
    expect((await reader.countItemsByKind()).size).toBe(0);
    expect(readItemListing).not.toHaveBeenCalled();
  });
});
