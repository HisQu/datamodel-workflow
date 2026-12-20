import { describe, expect, it } from "vitest";
import { cardGeometry, CARD, frameAnchors, THEN_Y, type GraphDensity, type Point } from "./cardGeometry";
import { absoluteOrigins, edgeRoutes } from "./edgeRoutes";
import { layoutWorkflowGraph, type GraphOrientation } from "./graphLayout";
import {
  ANNOTATE_AND_MODEL,
  denseWorkflow,
  fixtureCatalogue,
  fixtureWorkflow,
  GUIDELINE_ITEM,
  PREPARE_SUBJECT,
  WORKFLOWS,
} from "./processFixtures";
import { SKIP_CHANNELS } from "./skipChannels";
import type { WorkflowDefinition } from "../../../api/content/processDefinitions";
import { isExpandable, workflowGraph, type GraphNode } from "./workflowGraph";

const annotateAndModel = fixtureWorkflow(ANNOTATE_AND_MODEL);

/** The graph as the view lays it out, with each edge's route and the anchors it must meet. */
function drawn(
  expanded: ReadonlySet<string>,
  density: GraphDensity = "standard",
  open: ReadonlySet<string> = new Set(),
  orientation: GraphOrientation = "horizontal",
  catalogue = fixtureCatalogue(),
) {
  const graph = workflowGraph(annotateAndModel, catalogue, expanded);
  const isFrame = (node: GraphNode) => isExpandable(node) && node.expanded;
  const geometry = new Map(
    graph.nodes
      .filter((node) => !isFrame(node))
      .map((node) => [node.id, cardGeometry(node, { density, open: open.has(node.id), orientation })]),
  );
  const boxes = layoutWorkflowGraph(graph, (node) => geometry.get(node.id) ?? { width: 0, height: 0 }, orientation);
  const anchorsOf = (node: GraphNode) => {
    const card = geometry.get(node.id);
    const box = boxes.get(node.id);
    return (
      card ?? {
        anchors: box === undefined ? new Map<string, Point>() : frameAnchors(node, box.width, box.height),
        thenY: THEN_Y,
      }
    );
  };
  return {
    graph,
    boxes,
    routes: edgeRoutes(graph, boxes, anchorsOf, orientation),
    origins: absoluteOrigins(graph, boxes),
    anchorsOf,
  };
}

/** The first and last point of an SVG path. */
function ends(path: string): { start: Point; end: Point } {
  const numbers = [...path.matchAll(/-?\d+(?:\.\d+)?/g)].map((match) => Number(match[0]));
  return {
    start: { x: numbers[0] ?? NaN, y: numbers[1] ?? NaN },
    end: { x: numbers.at(-2) ?? NaN, y: numbers.at(-1) ?? NaN },
  };
}

/** A node and every open frame it is drawn in. */
function withFrames(nodes: readonly GraphNode[], id: string): string[] {
  const parentOf = new Map(nodes.map((node) => [node.id, node.parentId]));
  const chain = [id];
  for (let parent = parentOf.get(id); parent !== undefined && parent !== null; parent = parentOf.get(parent))
    chain.push(parent);
  return chain;
}

/** The fixture with a second step in "Prepare the subject", which reads inputs of its own beside its column. */
function withSecondPreparationStep() {
  const workflows = WORKFLOWS.map((workflow) =>
    workflow.reference === PREPARE_SUBJECT
      ? {
          ...workflow,
          steps: [
            ...workflow.steps,
            {
              kind: "step" as const,
              key: "render",
              role: "main" as const,
              step: "step-render@1",
              start: "automatic" as const,
              inputBindings: {},
            },
          ],
        }
      : workflow,
  );
  return fixtureCatalogue({ workflows: new Map(workflows.map((workflow) => [workflow.reference, workflow])) });
}

describe("edgeRoutes", () => {
  // Johannes, 4 Nov 23:42: "the lines from t he right cards overlap that would be nice if its fixed".
  it.each([
    ["collapsed", new Set<string>()],
    ["with every input open", new Set(["prepare_subject", `artifact:${GUIDELINE_ITEM}`])],
  ])(
    "in the vertical layout, no line from an input card shares a segment with another line (%s)",
    (_name, expanded) => {
      const { graph, routes } = drawn(expanded, "standard", new Set(), "vertical");
      const main = new Set(graph.nodes.filter((node) => node.band === "main").map((node) => node.id));
      const runs = (id: string) => {
        const points = routes.get(id)?.points ?? [];
        return points.slice(1).map((end, index) => ({ start: points[index] ?? end, end }));
      };
      const shared = (a: { start: Point; end: Point }, b: { start: Point; end: Point }) => {
        const along = (axis: "x" | "y", other: "x" | "y") =>
          Math.abs(a.start[axis] - a.end[axis]) < 0.5 &&
          Math.abs(b.start[axis] - b.end[axis]) < 0.5 &&
          Math.abs(a.start[axis] - b.start[axis]) < 0.5 &&
          Math.min(Math.max(a.start[other], a.end[other]), Math.max(b.start[other], b.end[other])) -
            Math.max(Math.min(a.start[other], a.end[other]), Math.min(b.start[other], b.end[other])) >
            1;
        return along("x", "y") || along("y", "x");
      };
      const feeds = graph.edges.filter((edge) => edge.route === "feed" && main.has(edge.target));
      expect(feeds.length).toBeGreaterThan(1);
      for (const feed of feeds) {
        for (const other of graph.edges.filter(
          (candidate) => candidate.id !== feed.id && candidate.sourcePort !== feed.sourcePort,
        )) {
          const overlaps = runs(feed.id).some((run) => runs(other.id).some((otherRun) => shared(run, otherRun)));
          expect(overlaps, `${feed.id} shares a segment with ${other.id}`).toBe(false);
        }
      }
    },
  );

  // Johannes, 4 Nov 23:23: "maybe leave the input points on the left and the tools on the top but make the outputs go to the bottom
  // of the card that shrinks the footprint".
  it.each([
    ["collapsed", new Set<string>()],
    ["with every input open", new Set(["prepare_subject", `artifact:${GUIDELINE_ITEM}`])],
  ])(
    "in the vertical layout, a step's outputs leave its bottom; its inputs stay on the left and its feeds on top (%s)",
    (_name, expanded) => {
      const { graph, routes, boxes, origins } = drawn(expanded, "standard", new Set(), "vertical");
      const steps = new Set(
        graph.nodes.filter((node) => node.band === "main" && node.kind === "step").map((node) => node.id),
      );
      const between = graph.edges.filter(
        (edge) => steps.has(edge.source) && steps.has(edge.target) && edge.kind !== "then",
      );
      const feeds = graph.edges.filter((edge) => steps.has(edge.target) && edge.route === "feed");
      expect(between.length).toBeGreaterThan(0);
      expect(feeds.length).toBeGreaterThan(0);
      const placed = (id: string) => {
        const at = origins.get(id);
        const box = boxes.get(id);
        if (at === undefined || box === undefined) throw new Error(`no box for ${id}`);
        return { ...at, width: box.width, height: box.height };
      };
      for (const edge of [...between, ...feeds]) {
        const route = routes.get(edge.id);
        if (route === undefined) throw new Error(`no route for ${edge.id}`);
        const target = placed(edge.target);
        const last = route.points.at(-2) ?? route.target;
        if (edge.route === "feed") {
          expect(route.target.y, `${edge.id} ends on the top edge`).toBeLessThanOrEqual(target.y);
          expect(last.y, `${edge.id} comes in from above`).toBeLessThan(route.target.y);
          continue;
        }
        const source = placed(edge.source);
        expect(route.source.y, `${edge.id} leaves its step at the bottom`).toBeCloseTo(source.y + source.height, 0);
        expect(route.target.x, `${edge.id} ends on the left edge`).toBeLessThanOrEqual(target.x);
        expect(last.x, `${edge.id} comes in from the left`).toBeLessThan(route.target.x);
      }
    },
  );

  // F59: in the column, no line between steps or from an input passes through a card on its way.
  it.each([
    ["collapsed", new Set<string>(), fixtureCatalogue()],
    ["with every input open", new Set(["prepare_subject", `artifact:${GUIDELINE_ITEM}`]), fixtureCatalogue()],
    // An open input with inputs of its own beside its column (Sol's repro, round 3).
    ["with an open input that has inputs of its own", new Set(["prepare_subject"]), withSecondPreparationStep()],
  ])("routes the vertical layout's lines beside the cards, never through them (%s)", (_name, expanded, catalogue) => {
    const { graph, routes, origins, boxes } = drawn(expanded, "standard", new Set(), "vertical", catalogue);
    const cards = graph.nodes.flatMap((node) => {
      const at = origins.get(node.id);
      const box = boxes.get(node.id);
      return at === undefined || box === undefined
        ? []
        : [{ id: node.id, left: at.x, top: at.y, right: at.x + box.width, bottom: at.y + box.height }];
    });
    const main = new Set(graph.nodes.filter((node) => node.band === "main").map((node) => node.id));
    for (const edge of graph.edges) {
      const route = routes.get(edge.id);
      // Only a line between inputs of one cluster may curve; every line into a step runs in the channels.
      expect(route?.curve === true && main.has(edge.target), `${edge.id} curves into a step`).toBe(false);
      if (route === undefined || route.curve) continue;
      // A line may pass through its own ends and the open inputs around them, never through another card.
      const ownEnds = new Set([edge.source, edge.target].flatMap((id) => withFrames(graph.nodes, id)));
      route.points.slice(1).forEach((corner, index) => {
        const before = route.points[index] ?? corner;
        for (const card of cards.filter((candidate) => !ownEnds.has(candidate.id))) {
          // Strictly inside, so a line along a card's edge does not count.
          const crosses =
            Math.max(before.x, corner.x) > card.left + 1 &&
            Math.min(before.x, corner.x) < card.right - 1 &&
            Math.max(before.y, corner.y) > card.top + 1 &&
            Math.min(before.y, corner.y) < card.bottom - 1;
          expect(crosses, `${edge.id} crosses ${card.id}`).toBe(false);
        }
      });
    }
  });

  it.each([
    ["collapsed", new Set<string>(), "standard" as const, new Set<string>(), "horizontal" as const],
    [
      "with every input open",
      new Set(["prepare_subject", `artifact:${GUIDELINE_ITEM}`]),
      "standard" as const,
      new Set<string>(),
      "horizontal" as const,
    ],
    ["compact, with a card open", new Set<string>(), "compact" as const, new Set(["propose"]), "horizontal" as const],
    ["vertical, collapsed", new Set<string>(), "standard" as const, new Set<string>(), "vertical" as const],
    [
      "vertical, with every input open",
      new Set(["prepare_subject", `artifact:${GUIDELINE_ITEM}`]),
      "standard" as const,
      new Set<string>(),
      "vertical" as const,
    ],
  ])("starts and ends every edge on its ports (%s)", (_name, expanded, density, open, orientation) => {
    const { graph, routes, boxes, origins, anchorsOf } = drawn(expanded, density, open, orientation);
    expect(routes.size).toBe(graph.edges.length);
    for (const edge of graph.edges) {
      const route = routes.get(edge.id);
      const source = graph.nodes.find((node) => node.id === edge.source);
      const target = graph.nodes.find((node) => node.id === edge.target);
      if (route === undefined || source === undefined || target === undefined) {
        throw new Error(`no route for ${edge.id}`);
      }
      const { start, end } = ends(route.path);
      const sourceOrigin = origins.get(source.id) ?? { x: NaN, y: NaN };
      const targetOrigin = origins.get(target.id) ?? { x: NaN, y: NaN };
      const at = (anchor: Point | undefined, origin: Point) =>
        anchor === undefined ? undefined : { x: origin.x + anchor.x, y: origin.y + anchor.y };
      // `then` leaves a card's side at header height; in the vertical layout, its bottom left corner, clear of the outputs' words.
      const sourceBox = boxes.get(source.id);
      const thenOut =
        orientation === "vertical" ? { x: 0, y: sourceBox?.height ?? NaN } : { x: sourceBox?.width ?? NaN, y: THEN_Y };
      const expectedStart =
        edge.sourcePort === null
          ? at(thenOut, sourceOrigin)
          : at(anchorsOf(source).anchors.get(edge.sourcePort), sourceOrigin);
      const expectedEnd =
        edge.targetPort === null
          ? { x: targetOrigin.x, y: targetOrigin.y + THEN_Y }
          : at(anchorsOf(target).anchors.get(edge.targetPort), targetOrigin);
      expect(start.x).toBeCloseTo(expectedStart?.x ?? NaN, 0);
      expect(start.y).toBeCloseTo(expectedStart?.y ?? NaN, 0);
      expect(end.x).toBeCloseTo(expectedEnd?.x ?? NaN, 0);
      expect(end.y).toBeCloseTo(expectedEnd?.y ?? NaN, 0);
    }
  });

  it("ends an input's edge at the top of its tab, above the card", () => {
    const { graph, anchorsOf } = drawn(new Set());
    const annotate = graph.nodes.find((node) => node.id === "annotate");
    expect(annotate === undefined ? undefined : anchorsOf(annotate).anchors.get("in:guideline")?.y).toBe(
      -CARD.tab.rise,
    );
  });
});

describe("skip lanes", () => {
  /** The fixture pipeline (one skip edge) and a Workflow that runs it as an open sub-workflow. */
  function nested() {
    const outer: WorkflowDefinition = {
      reference: "0192f0e2-aaaa-7000-8000-0000000000ff@c0ffeef",
      name: "Outer",
      description: "",
      exports: {},
      steps: [
        {
          kind: "workflow",
          key: "inner",
          role: "main",
          workflow: ANNOTATE_AND_MODEL,
          inputBindings: {},
          definitions: {},
        },
      ],
    };
    const base = fixtureCatalogue();
    const catalogue = fixtureCatalogue({ workflows: new Map([...base.workflows, [outer.reference, outer]]) });
    const graph = workflowGraph(outer, catalogue, new Set(["inner"]));
    const geometry = new Map(
      graph.nodes
        .filter((node) => !(isExpandable(node) && node.expanded))
        .map((node) => [node.id, cardGeometry(node, { density: "standard", open: false })]),
    );
    const boxes = layoutWorkflowGraph(graph, (node) => geometry.get(node.id) ?? { width: 0, height: 0 });
    const routes = edgeRoutes(graph, boxes, (node) => geometry.get(node.id) ?? { anchors: new Map(), thenY: THEN_Y });
    return { graph, boxes, routes };
  }

  it("keeps the lanes of edges that skip steps inside the open frame of their level", () => {
    const { graph, boxes, routes } = nested();
    const frame = boxes.get("inner");
    const skips = graph.edges.filter((edge) => edge.route === "skip");
    expect(skips.length).toBeGreaterThan(0);
    for (const edge of skips) {
      const extent = routes.get(edge.id)?.extent;
      expect(extent).toBeDefined();
      expect((extent?.y ?? 0) + (extent?.height ?? 0)).toBeLessThanOrEqual((frame?.y ?? 0) + (frame?.height ?? 0));
    }
  });

  it("reaches below every card at the top level, so the canvas fits the routes as well as the cards", () => {
    const { graph, boxes, routes } = drawn(new Set());
    const cardsBottom = Math.max(
      ...graph.nodes.map((node) => (boxes.get(node.id)?.y ?? 0) + (boxes.get(node.id)?.height ?? 0)),
    );
    const routesBottom = Math.max(...[...routes.values()].map((route) => route.extent.y + route.extent.height));
    expect(routesBottom).toBeGreaterThan(cardsBottom);
  });
});

describe("routes beside the cards", () => {
  /** Every card a route passes through, other than its own two and the frames around them. */
  function crossings(workflow: WorkflowDefinition, catalogue = fixtureCatalogue()) {
    const graph = workflowGraph(workflow, catalogue, new Set());
    const geometry = new Map(
      graph.nodes.map((node) => [node.id, cardGeometry(node, { density: "standard", open: false })]),
    );
    const boxes = layoutWorkflowGraph(graph, (node) => geometry.get(node.id) ?? { width: 0, height: 0 });
    const routes = edgeRoutes(graph, boxes, (node) => geometry.get(node.id) ?? { anchors: new Map(), thenY: THEN_Y });
    const origins = absoluteOrigins(graph, boxes);
    const cards = graph.nodes.flatMap((node) => {
      const at = origins.get(node.id);
      const box = boxes.get(node.id);
      return at === undefined || box === undefined
        ? []
        : [{ id: node.id, left: at.x + 1, right: at.x + box.width - 1, top: at.y + 1, bottom: at.y + box.height - 1 }];
    });
    const found: string[] = [];
    for (const edge of graph.edges) {
      const route = routes.get(edge.id);
      if (route === undefined || route.curve) {
        continue;
      }
      route.points.slice(1).forEach((end, index) => {
        const start = route.points[index] ?? end;
        for (const card of cards) {
          if (card.id === edge.source || card.id === edge.target) {
            continue;
          }
          // Runs are horizontal or vertical: a run crosses a card where both its spans overlap the card's.
          const overlaps =
            Math.max(start.x, end.x) > card.left &&
            Math.min(start.x, end.x) < card.right &&
            Math.max(start.y, end.y) > card.top &&
            Math.min(start.y, end.y) < card.bottom;
          if (overlaps) {
            found.push(`${edge.source} → ${edge.target} through ${card.id}`);
          }
        }
      });
    }
    return { found, skips: graph.edges.filter((edge) => edge.route === "skip").length };
  }

  it("never runs an edge through a card, however many edges skip steps", () => {
    const dense = crossings(denseWorkflow(32));
    expect(dense.skips).toBe(60);
    expect(dense.found).toEqual([]);
    expect(crossings(fixtureWorkflow(ANNOTATE_AND_MODEL)).found).toEqual([]);
    // runs an edge that skips steps under the row.
    {
      const { graph, routes, boxes, origins } = drawn(new Set());
      const skip = graph.edges.find((edge) => edge.route === "skip");
      const rowBottom = Math.max(
        ...graph.nodes
          .filter((node) => node.band === "main")
          .map((node) => (origins.get(node.id)?.y ?? 0) + (boxes.get(node.id)?.height ?? 0)),
      );
      const lowest = Math.max(
        ...[...(routes.get(skip?.id ?? "")?.path.matchAll(/-?\d+(?:\.\d+)?/g) ?? [])]
          .filter((_, index) => index % 2 === 1)
          .map((match) => Number(match[0])),
      );
      expect(lowest).toBeGreaterThan(rowBottom);
    }
  });

  it("widens the gap after a card by the channels of the edges leaving it", () => {
    const graph = workflowGraph(denseWorkflow(32), fixtureCatalogue(), new Set());
    const geometry = new Map(
      graph.nodes.map((node) => [node.id, cardGeometry(node, { density: "standard", open: false })]),
    );
    const boxes = layoutWorkflowGraph(graph, (node) => geometry.get(node.id) ?? { width: 0, height: 0 });
    const s0 = boxes.get("s0");
    const s1 = boxes.get("s1");
    // Sixty edges leave s0 to the right: their channels lie between s0 and s1.
    expect((s1?.x ?? 0) - ((s0?.x ?? 0) + (s0?.width ?? 0))).toBeGreaterThan(
      2 * (SKIP_CHANNELS.runMargin + 59 * SKIP_CHANNELS.runSpacing),
    );
  });
});
