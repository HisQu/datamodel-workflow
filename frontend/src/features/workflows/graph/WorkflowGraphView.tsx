import { Background, ReactFlow, ReactFlowProvider, useReactFlow, useStore, type AriaLabelConfig } from "@xyflow/react";
import "@xyflow/react/dist/base.css";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import type { ProcessCatalogue } from "../../../api/content/processDefinitions";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { classNames } from "../../../ui/styles/classNames";
import { cardGeometry, frameAnchors, THEN_Y, type CardGeometry, type GraphDensity } from "../model/cardGeometry";
import { absoluteOrigins, edgeRoutes } from "../model/edgeRoutes";
import { layoutWorkflowGraph, type NodeBox } from "../model/graphLayout";
import { isExpandable, type GraphNode, type WorkflowGraph } from "../model/workflowGraph";
import type { DetailContext } from "./detailLines";
import { flowElements } from "./flowElements";
import { fitsAt, fittedCanvasHeight, graphBounds, GRAPH_VIEWPORT, keepInView, openingViewport, pageCanvasHeight } from "./graphViewport";
import GraphZoomControls from "./GraphZoomControls";
import { nodeText } from "./nodeText";
import { PortEdge } from "./PortEdge";
import { ProcessCard, ProcessFrame } from "./ProcessNodes";

const NODE_TYPES = { processCard: ProcessCard, processFrame: ProcessFrame };
const EDGE_TYPES = { port: PortEdge };

/** `page`: the canvas fills the window below it; `content`: it is as tall as the graph, within bounds. */
export type CanvasSizing = "page" | "content";

interface WorkflowGraphViewProps {
  graph: WorkflowGraph;
  catalogue: ProcessCatalogue;
  states: ReadonlyMap<string, StepProgressState>;
  className?: string;
  sizing: CanvasSizing;
  /** How much a collapsed card shows (the user's setting). */
  density: GraphDensity;
  /** The cards open on their settings, by node ID. */
  opened: ReadonlySet<string>;
  /** In the context view: a line for a step card in place of its key fact, by node ID. */
  cardLines?: ReadonlyMap<string, string>;
}

/**
 * The Workflow as a graph (P-14): read-only, with zoom controls beside the canvas. It opens
 * fitted, at a readable zoom at least (`graphViewport`), and fits again when an input opens
 * or closes; opening a card keeps the zoom and moves the graph only enough to keep the
 * card in view. The nodes' own buttons and links are the keyboard path; the list view says
 * the same in text.
 */
export default function WorkflowGraphView(props: WorkflowGraphViewProps) {
  return (
    <ReactFlowProvider>
      <GraphCanvas {...props} />
    </ReactFlowProvider>
  );
}

function GraphCanvas({ graph, catalogue, states, className, sizing, density: chosenDensity, opened, cardLines }: WorkflowGraphViewProps) {
  // The context map's line on each card is its information: compact cards keep one line for it.
  const density = cardLines !== undefined && chosenDensity === "compact" ? "standard" : chosenDensity;
  const { t } = useTranslation();
  const { setViewport, getViewport } = useReactFlow();
  const canvasWidth = useStore((store) => store.width);
  const canvasHeight = useStore((store) => store.height);
  const geometries = useMemo(() => {
    const byNode = new Map<string, CardGeometry>();
    for (const node of graph.nodes) {
      if (!(isExpandable(node) && node.expanded)) {
        byNode.set(node.id, cardGeometry(node, { density, open: opened.has(node.id) }));
      }
    }
    return byNode;
  }, [graph, density, opened]);
  const boxes = useMemo(() => layoutWorkflowGraph(graph, (node) => geometries.get(node.id) ?? { width: 0, height: 0 }), [graph, geometries]);
  const routes = useMemo(
    () =>
      edgeRoutes(graph, boxes, (node) => {
        const geometry = geometries.get(node.id);
        const box = boxes.get(node.id);
        return geometry !== undefined ? geometry : { anchors: box === undefined ? new Map() : frameAnchors(node, box.width, box.height), thenY: THEN_Y };
      }),
    [graph, boxes, geometries],
  );
  const detailContexts = useMemo(() => detailContextsOf(graph, catalogue, opened), [graph, catalogue, opened]);
  const { nodes, edges } = useMemo(
    () =>
      flowElements(graph, boxes, routes, (node) => {
        const text = nodeText(node, states.get(node.id) ?? null, t);
        const line = cardLines?.get(node.id);
        const box = boxes.get(node.id);
        const geometry = geometries.get(node.id) ?? null;
        return {
          text: line === undefined ? text : { ...text, fact: line, label: `${text.label}. ${line}` },
          state: states.get(node.id) ?? null,
          geometry,
          frameAnchors: geometry === null && box !== undefined ? frameAnchors(node, box.width, box.height) : null,
          open: opened.has(node.id),
          details: detailContexts.get(node.id) ?? null,
        };
      }),
    [graph, boxes, routes, geometries, states, t, cardLines, opened, detailContexts],
  );
  const bounds = useMemo(() => graphBounds(topLevelBoxes(graph, boxes)), [graph, boxes]);
  const opening = useRef(false);
  const [canvas, setCanvas] = useState<HTMLDivElement | null>(null);
  const pageHeight = usePageHeight(sizing === "page" ? canvas : null);
  const ariaLabelConfig = useMemo<Partial<AriaLabelConfig>>(
    () => ({
      "node.a11yDescription.default": t("workflows.graph.nodeHint"),
      "node.a11yDescription.keyboardDisabled": t("workflows.graph.nodeHint"),
      "edge.a11yDescription.default": t("workflows.graph.edgeHint"),
    }),
    [t],
  );

  const open = useCallback(
    (animate: boolean) => {
      if (bounds !== null && canvasWidth > 0 && canvasHeight > 0) {
        void setViewport(openingViewport(bounds, { width: canvasWidth, height: canvasHeight }), { duration: animate ? 200 : 0 });
      }
    },
    [bounds, canvasWidth, canvasHeight, setViewport],
  );

  // What the graph shows changed (an input opened or closed, the density) or the canvas
  // resized: fit again, smoothly after the first time. A card opening or closing changes
  // only its own size, so it keeps the zoom (below).
  const ready = bounds !== null && canvasWidth > 0 && canvasHeight > 0;
  // A content-sized canvas grows with the graph, so its height follows an opened card:
  // only the page-sized canvas's height is the window's.
  const fitKey = `${graph.nodes.map((node) => node.id).join("\n")}|${density}|${String(canvasWidth)}x${sizing === "page" ? String(canvasHeight) : ""}`;
  const openLatest = useRef(open);
  useLayoutEffect(() => {
    openLatest.current = open;
  });
  useEffect(() => {
    if (!ready) {
      return undefined;
    }
    const animate = opening.current && !prefersReducedMotion();
    const frame = window.requestAnimationFrame(() => {
      opening.current = true;
      openLatest.current(animate);
    });
    return () => {
      window.cancelAnimationFrame(frame);
    };
  }, [ready, fitKey]);

  // A card opened: keep the zoom and move only enough to show it. If the whole graph was in
  // view and no longer is, zoom out just enough, never below the readable zoom, so that no
  // step is cut off.
  const lastOpened = useRef(opened);
  const lastBounds = useRef(bounds);
  useEffect(() => {
    const added = [...opened].find((id) => !lastOpened.current.has(id));
    const before = lastBounds.current;
    lastOpened.current = opened;
    lastBounds.current = bounds;
    const origin = added === undefined ? undefined : absoluteOrigins(graph, boxes).get(added);
    const box = added === undefined ? undefined : boxes.get(added);
    if (origin === undefined || box === undefined || bounds === null || canvasWidth === 0) {
      return;
    }
    const canvasSize = { width: canvasWidth, height: canvasHeight };
    const current = getViewport();
    const fitted = openingViewport(bounds, canvasSize);
    const next = before !== null && fitsAt(before, current.zoom, canvasSize) && fitted.zoom < current.zoom ? fitted : keepInView(current, { ...origin, width: box.width, height: box.height }, canvasSize);
    if (next !== null) {
      void setViewport(next, { duration: prefersReducedMotion() ? 0 : 200 });
    }
  }, [opened, graph, boxes, bounds, canvasWidth, canvasHeight, getViewport, setViewport]);

  const style: CSSProperties =
    sizing === "page" ? { height: pageHeight } : { height: fittedCanvasHeight(bounds, canvasWidth), maxHeight: GRAPH_VIEWPORT.maxHeight };
  return (
    <div ref={setCanvas} className={classNames("flex", className)} style={style} role="region" aria-label={t("workflows.graph.label")}>
      <div className="min-w-0 flex-1">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={NODE_TYPES}
          edgeTypes={EDGE_TYPES}
          minZoom={0.2}
          maxZoom={2}
          nodesDraggable={false}
          nodesConnectable={false}
          nodesFocusable={false}
          edgesFocusable={false}
          elementsSelectable={false}
          zoomOnDoubleClick={false}
          ariaLabelConfig={ariaLabelConfig}
          className="app-flow"
        >
          <Background gap={24} size={1} />
        </ReactFlow>
      </div>
      <GraphZoomControls
        onFit={() => {
          open(!prefersReducedMotion());
        }}
      />
    </div>
  );
}

/** What each open card's settings say about its level: its siblings' numbers and its predecessor. */
function detailContextsOf(graph: WorkflowGraph, catalogue: ProcessCatalogue, opened: ReadonlySet<string>): ReadonlyMap<string, Omit<DetailContext, "promptSections">> {
  const contexts = new Map<string, Omit<DetailContext, "promptSections">>();
  for (const id of opened) {
    const node = graph.nodes.find((candidate) => candidate.id === id);
    if (node === undefined) {
      continue;
    }
    const siblings = graph.nodes.filter((candidate) => candidate.parentId === node.parentId);
    const numbers = new Map(siblings.flatMap((sibling): [string, string][] => (stepNode(sibling) && sibling.number !== null ? [[sibling.stepKey, sibling.number]] : [])));
    const pipeline = siblings.filter((sibling) => sibling.band === "main" && stepNode(sibling));
    const index = pipeline.findIndex((sibling) => sibling.id === id);
    const previous = index > 0 ? pipeline[index - 1] : undefined;
    contexts.set(id, {
      catalogue,
      numberOf: (stepKey) => numbers.get(stepKey) ?? null,
      previousStep: previous !== undefined && stepNode(previous) ? previous.stepKey : null,
    });
  }
  return contexts;
}

function stepNode(node: GraphNode): node is Extract<GraphNode, { kind: "step" | "sub_workflow" }> {
  return node.kind === "step" || node.kind === "sub_workflow";
}

/** The height that fills the window below `element`, followed as the window resizes. */
function usePageHeight(element: HTMLElement | null): number {
  const [height, setHeight] = useState<number>(GRAPH_VIEWPORT.pageMinHeight);
  useLayoutEffect(() => {
    if (element === null) {
      return undefined;
    }
    // Measured where the page is scrolled to its top, so scrolling does not resize it.
    const scroller = scrollParent(element);
    const measure = () => {
      const top = element.getBoundingClientRect().top + (scroller?.scrollTop ?? window.scrollY);
      setHeight(pageCanvasHeight(top, window.innerHeight));
    };
    measure();
    window.addEventListener("resize", measure);
    return () => {
      window.removeEventListener("resize", measure);
    };
  }, [element]);
  return height;
}

function scrollParent(element: HTMLElement): HTMLElement | null {
  for (let parent = element.parentElement; parent !== null; parent = parent.parentElement) {
    const { overflowY } = window.getComputedStyle(parent);
    if (overflowY === "auto" || overflowY === "scroll") {
      return parent;
    }
  }
  return null;
}

function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** The boxes of the nodes outside any frame: together they are the whole graph. */
function topLevelBoxes(graph: WorkflowGraph, boxes: ReadonlyMap<string, NodeBox>): NodeBox[] {
  return graph.nodes.flatMap((node) => {
    const box = node.parentId === null ? boxes.get(node.id) : undefined;
    return box === undefined ? [] : [box];
  });
}
