import { beforeEach, expect, it, vi } from "vitest";
import type { ArtifactSummary } from "../../../api/content/processDefinitions";
import i18n from "../../../i18n";
import {
  ANNOTATE_AND_MODEL,
  BUILD_GUIDELINE,
  fixtureCatalogue,
  fixtureWorkflow,
  GUIDELINE,
  GUIDELINE_ITEM,
} from "../model/processFixtures";
import { workflowGraph } from "../model/workflowGraph";
import { sourceCardFacts } from "./inputCardFacts";
import { readItemFacts } from "./itemFacts";

const { readProcessItem } = vi.hoisted(() => ({ readProcessItem: vi.fn() }));
vi.mock("../../../api/content/processItemsApi", async (original) => ({
  ...(await original<object>()),
  readProcessItem,
}));
vi.mock("../../../api/content/versionsApi", () => ({ getVersionLabels: () => Promise.resolve([]) }));

beforeEach(() => readProcessItem.mockReset());

// Spec: F61 (a card says "made by hand" or "made by ‹Workflow›") and processes.md P-13: where a Run is recorded
// without a Workflow the card says just that, and never "by hand".
it.each<[string, ArtifactSummary["madeBy"], string, string]>([
  [
    "a run of a Workflow",
    { workflow: BUILD_GUIDELINE, thread: "run-1" },
    "Made by a Run of “Build the annotation guideline”",
    "Erstellt von einem Durchlauf von „Build the annotation guideline“",
  ],
  [
    "a run of a Workflow that can't be read",
    { workflow: "removed@1", thread: "run-1" },
    "Made by a Run of “removed@1”",
    "Erstellt von einem Durchlauf von „removed@1“",
  ],
  ["a Run without a Workflow", { workflow: null, thread: "run-1" }, "Made in a Run", "In einem Durchlauf erstellt"],
  ["nothing recorded", null, "Made by hand", "Von Hand erstellt"],
])("says on the graph's card what made an artifact: %s", (_maker, madeBy, english, german) => {
  const artifacts = new Map([[GUIDELINE_ITEM, { ...GUIDELINE, madeBy }]]);
  const graph = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), fixtureCatalogue({ artifacts }), new Set());
  const node = graph.nodes.find((candidate) => candidate.kind === "artifact");
  if (node?.kind !== "artifact") throw new Error("the fixture Workflow reads the guideline");
  expect(sourceCardFacts(node, "Guideline", i18n.getFixedT("en")).origin).toBe(english);
  expect(sourceCardFacts(node, "Guideline", i18n.getFixedT("de")).origin).toBe(german);
});

// Spec: the same for a step's input card, which reads the Workflow's name itself, and only where one is recorded.
it.each<[string, ArtifactSummary["madeBy"], object, number]>([
  ["a run of a Workflow", { workflow: "maker@1", thread: null }, { kind: "workflow", name: "Build the guide" }, 2],
  ["a Run without a Workflow", { workflow: null, thread: "run-1" }, { kind: "run", thread: "run-1" }, 1],
  ["nothing recorded", null, { kind: "hand" }, 1],
])("reads the origin of a step's item: %s", async (_maker, madeBy, origin, reads) => {
  readProcessItem.mockImplementation((reference: string) =>
    Promise.resolve(
      reference === "guide@1"
        ? { kind: "artifact", artifact: { reference, name: "Guide", madeBy } }
        : { kind: "workflow", workflow: { reference, name: "Build the guide" } },
    ),
  );
  const facts = await readItemFacts("fictional-project", ["guide@1"], new AbortController().signal);
  expect(facts.get("guide@1")?.origin).toMatchObject(origin);
  expect(readProcessItem).toHaveBeenCalledTimes(reads);
});
