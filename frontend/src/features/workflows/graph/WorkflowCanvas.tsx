import {
  Background,
  ReactFlow,
  ReactFlowProvider,
  useNodesState,
  useReactFlow,
  useStore,
  type AriaLabelConfig,
  type Connection,
} from "@xyflow/react";
import "@xyflow/react/dist/base.css";
import {
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type DragEvent,
} from "react";
import { useTranslation } from "react-i18next";
import type { ProcessCatalogue } from "../../../api/content/processDefinitions";
import { scrollPaneOf } from "../../../shared/layout/scrollPane";
import { prefersReducedMotion } from "../../../ui/reducedMotion";
import { classNames } from "../../../ui/styles/classNames";
import { cardGeometry, frameAnchors, THEN_Y, type CardGeometry, type GraphDensity } from "../model/cardGeometry";
import { absoluteOrigins, edgeRoutes } from "../model/edgeRoutes";
import { layoutWorkflowGraph, type GraphOrientation, type NodeBox } from "../model/graphLayout";
import type { GraphRun } from "../model/graphRun";
import { bindingOfConnection, type DrawnConnection } from "../model/graphPorts";
import type { PlacementAxes } from "../model/placementAxes";
import { isExpandable, isPlacementNode, type WorkflowGraph } from "../model/workflowGraph";
import { connectionAllowed, type CanvasEditing } from "./canvasEditing";
import { cardInteraction } from "./cardInteraction";
import { GraphActionsContext } from "./graphActions";
import type { DetailContext } from "./detailLines";
import { flowElements, type ProcessFlowNode } from "./flowElements";
import {
  canvasSize,
  fitsAt,
  graphBounds,
  GRAPH_VIEWPORT,
  keepInView,
  openingViewport,
  pageCanvasHeight,
} from "./graphViewport";
import GraphZoomControls from "./GraphZoomControls";
import { cardWords } from "./cardWords";
import { nodeText } from "./nodeText";
import { PortEdge } from "./PortEdge";
import { ProcessCard, ProcessFrame } from "./ProcessCard";

const NODE_TYPES = { processCard: ProcessCard, processFrame: ProcessFrame };
const EDGE_TYPES = { port: PortEdge };

/** `page`: the canvas fills the window below it; `content`: it is as tall as the graph, within bounds. */
export type CanvasSizing = "page" | "content";

interface WorkflowCanvasProps {
  graph: WorkflowGraph;
  catalogue: ProcessCatalogue;
  /** The Run the run graph shows (WD-4); `null` on the Workflow graph, which shows none. */
  run: GraphRun | null;
  className?: string;
  sizing: CanvasSizing;
  /** How much a collapsed card shows (the user's setting). */
  density: GraphDensity;
  /** Which way the pipeline runs (the user's setting, F59); the editor's row is horizontal. */
  orientation?: GraphOrientation;
  /** The cards open on their settings, by node ID. */
  opened: ReadonlySet<string>;
  /** In the context view: a line for a step card in place of its key fact, by node ID. */
  cardLines?: ReadonlyMap<string, string>;
  /** The editor's gestures and marks; without it the canvas is the read view. */
  editing?: CanvasEditing;
  /** In a Thread: the address of a step's latest entry, which its state chip opens. */
  stepLinkInThread?: ((progressKey: string) => string | null) | null;
  /** Each step card's placement axes by node ID (`placementAxes`): a saved version's plans, or the editor's draft check's (WD-1+3 D-6). */
  axes?: ReadonlyMap<string, PlacementAxes>;
}

const NO_AXES: ReadonlyMap<string, PlacementAxes> = new Map();

/**
 * The Workflow as a graph (P-14), for reading and for editing (component audit G10): the
 * same layout, cards, ports and edges, with zoom controls beside the canvas. It opens
 * fitted, at a readable zoom at least (`graphViewport`), and fits again when an input opens
 * or closes; opening a card keeps the zoom and moves the graph only enough to keep the
 * card in view. With `editing`, a part dragged onto an input binds it, a main step dragged
 * along the row moves, and a palette item dropped on the canvas is added (AU-6). The
 * nodes' own buttons and links are the keyboard path; the list view and the editor's
 * inspector say and do the same in text.
 */
export default function WorkflowCanvas(props: WorkflowCanvasProps) {
  return (
    <ReactFlowProvider>
      <GraphCanvas {...props} />
    </ReactFlowProvider>
  );
}

function GraphCanvas({
  graph,
  catalogue,
  run,
  className,
  sizing,
  density: chosenDensity,
  orientation = "horizontal",
  opened,
  cardLines,
  editing,
  stepLinkInThread = null,
  axes = NO_AXES,
}: WorkflowCanvasProps) {
  // The context map's line on each card is its information: compact cards keep one line for it.
  const density = cardLines !== undefined && chosenDensity === "compact" ? "standard" : chosenDensity;
  const { t } = useTranslation();
  const { setViewport, getViewport, screenToFlowPosition } = useReactFlow();
  const canvasWidth = useStore((store) => store.width);
  const canvasHeight = useStore((store) => store.height);
  const runOf = useCallback((nodeId: string) => run?.get(nodeId) ?? null, [run]);
  const texts = useMemo(
    () => new Map(graph.nodes.map((node) => [node.id, nodeText(node, runOf(node.id)?.state ?? null, t)])),
    [graph, runOf, t],
  );
  // What each card offers, decided here at the boundary: the card only renders it. The read view's actions say whether cards edit.
  const edits = (useContext(GraphActionsContext)?.edit ?? null) !== null;
  const interactions = useMemo(
    () =>
      new Map(
        graph.nodes.map((node) => [
          node.id,
          cardInteraction(node, texts.get(node.id)?.title ?? "", editing, { stepLinkInThread, edits }),
        ]),
      ),
    [graph, texts, editing, stepLinkInThread, edits],
  );
  const geometries = useMemo(() => {
    const byNode = new Map<string, CardGeometry>();
    for (const node of graph.nodes) {
      const text = texts.get(node.id);
      const interaction = interactions.get(node.id);
      if (!(isExpandable(node) && node.expanded) && text !== undefined && interaction !== undefined) {
        // Each card is wide enough for its kind, chips and port names (R4); on the run graph it is tall enough for its line (taste r2, T1-1).
        const words = cardWords(
          node,
          text,
          runOf(node.id)?.state ?? null,
          interaction,
          axes.get(node.id)?.needsPerson === true,
          t,
        );
        const runLine = run === null ? undefined : cardLines?.get(node.id);
        byNode.set(
          node.id,
          cardGeometry(node, {
            density,
            open: opened.has(node.id),
            orientation,
            words: runLine === undefined ? words : { ...words, line: runLine.length },
          }),
        );
      }
    }
    return byNode;
  }, [graph, texts, interactions, runOf, run, cardLines, axes, density, opened, orientation, t]);
  const boxes = useMemo(
    () => layoutWorkflowGraph(graph, (node) => geometries.get(node.id) ?? { width: 0, height: 0 }, orientation),
    [graph, geometries, orientation],
  );
  const routes = useMemo(
    () =>
      edgeRoutes(
        graph,
        boxes,
        (node) => {
          const geometry = geometries.get(node.id);
          const box = boxes.get(node.id);
          return geometry !== undefined
            ? geometry
            : { anchors: box === undefined ? new Map() : frameAnchors(node, box.width, box.height), thenY: THEN_Y };
        },
        orientation,
      ),
    [graph, boxes, geometries, orientation],
  );
  const detailContexts = useMemo(
    () => detailContextsOf(graph, catalogue, opened, axes),
    [graph, catalogue, opened, axes],
  );
  const { nodes, edges } = useMemo(
    () =>
      flowElements(graph, boxes, routes, (node) => {
        const text = texts.get(node.id) ?? nodeText(node, runOf(node.id)?.state ?? null, t);
        const line = cardLines?.get(node.id);
        const box = boxes.get(node.id);
        const geometry = geometries.get(node.id) ?? null;
        return {
          text: line === undefined ? text : { ...text, fact: line, label: `${text.label}. ${line}` },
          run: runOf(node.id),
          axes: axes.get(node.id) ?? null,
          geometry,
          frameAnchors: geometry === null && box !== undefined ? frameAnchors(node, box.width, box.height) : null,
          open: opened.has(node.id),
          details: detailContexts.get(node.id) ?? null,
          interaction:
            interactions.get(node.id) ?? cardInteraction(node, text.title, editing, { stepLinkInThread, edits }),
        };
      }),
    [
      graph,
      boxes,
      routes,
      geometries,
      texts,
      interactions,
      runOf,
      axes,
      t,
      cardLines,
      opened,
      detailContexts,
      editing,
      stepLinkInThread,
      edits,
    ],
  );
  // In the editor React Flow moves a dragged card in its own state. A new layout replaces
  // it before the next paint, never during a drag; the read view draws the layout as it is.
  const [draggedNodes, setDraggedNodes, onNodesChange] = useNodesState<ProcessFlowNode>(nodes);
  const [dragging, setDragging] = useState(false);
  useLayoutEffect(() => {
    if (!dragging) {
      setDraggedNodes(nodes);
    }
  }, [nodes, dragging, setDraggedNodes]);
  const flowNodes = editing === undefined ? nodes : draggedNodes;
  // The graph is its cards and its edges: lanes under a row reach below every card.
  const cardBounds = useMemo(() => graphBounds(topLevelBoxes(graph, boxes)), [graph, boxes]);
  const bounds = useMemo(
    () => graphBounds([...topLevelBoxes(graph, boxes), ...[...routes.values()].map((route) => route.extent)]),
    [graph, boxes, routes],
  );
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
        void setViewport(openingViewport(bounds, { width: canvasWidth, height: canvasHeight }), {
          duration: animate ? 200 : 0,
        });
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
  // Which nodes are shown, not their order: a step moved in the editor keeps the view.
  const fitKey = `${graph.nodes
    .map((node) => node.id)
    .sort()
    .join("\n")}|${density}|${orientation}|${String(canvasWidth)}x${sizing === "page" ? String(canvasHeight) : ""}`;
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
    const next =
      before !== null && fitsAt(before, current.zoom, canvasSize) && fitted.zoom < current.zoom
        ? fitted
        : keepInView(current, { ...origin, width: box.width, height: box.height }, canvasSize);
    if (next !== null) {
      void setViewport(next, { duration: prefersReducedMotion() ? 0 : 200 });
    }
  }, [opened, graph, boxes, bounds, canvasWidth, canvasHeight, getViewport, setViewport]);

  const gestures =
    editing === undefined ? null : editGestures(editing, flowNodes, graph, boxes, screenToFlowPosition, setDragging);
  const size = canvasSize(sizing, cardBounds, bounds, canvasWidth, pageHeight);
  const style: CSSProperties = { height: size.height, maxHeight: size.maxHeight };
  return (
    <div
      ref={setCanvas}
      className={classNames(
        "flex",
        editing === undefined ? "" : "app-flow-editing",
        run === null ? "" : "app-flow-run",
        className,
      )}
      style={style}
      role="region"
      aria-label={t(
        editing !== undefined
          ? "workflows.edit.graphLabel"
          : run === null
            ? "workflows.graph.label"
            : "threads.runGraph.label",
      )}
      onDragOver={gestures?.dragOver}
      onDrop={gestures?.drop}
    >
      <div className="min-w-0 flex-1">
        <ReactFlow
          nodes={flowNodes}
          edges={edges}
          nodeTypes={NODE_TYPES}
          edgeTypes={EDGE_TYPES}
          onNodesChange={onNodesChange}
          onNodeDragStart={gestures?.dragStart}
          onNodeDragStop={gestures?.dragStop}
          onConnect={gestures?.connect}
          isValidConnection={gestures?.valid}
          minZoom={0.2}
          maxZoom={2}
          nodesDraggable={editing !== undefined}
          nodesConnectable={editing !== undefined}
          nodesFocusable={false}
          edgesFocusable={false}
          elementsSelectable={false}
          zoomOnDoubleClick={false}
          ariaLabelConfig={ariaLabelConfig}
          className="app-flow"
        >
          {/* The run graph's tinted canvas has no grid, so it never reads as the Workflow graph (F131). */}
          {run === null ? <Background gap={24} size={1} /> : null}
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

/** The editor's gestures, each one draft action (AU-6): bind, move along the row, drop from the palette. */
function editGestures(
  editing: CanvasEditing,
  nodes: readonly ProcessFlowNode[],
  graph: WorkflowGraph,
  boxes: ReadonlyMap<string, NodeBox>,
  screenToFlowPosition: (point: { x: number; y: number }) => { x: number; y: number },
  setDragging: (active: boolean) => void,
) {
  const mainTop = Math.min(
    ...graph.nodes
      .filter((node) => node.parentId === null && node.band === "main")
      .map((node) => boxes.get(node.id)?.y ?? Number.POSITIVE_INFINITY),
  );
  return {
    connect: (connection: Connection) => {
      const binding = bindingOfConnection(connection);
      if (binding !== null) {
        editing.onBind(binding.key, binding.slot, binding.from);
      }
    },
    valid: (connection: DrawnConnection) => connectionAllowed(connection, editing),
    dragStart: () => {
      setDragging(true);
    },
    dragStop: (_event: unknown, moved: ProcessFlowNode) => {
      // The main step it now stands before: the first whose centre lies right of its centre.
      const centre = (node: ProcessFlowNode) => node.position.x + (node.width ?? 0) / 2;
      const row = nodes
        .filter((node) => node.data.node.parentId === null && node.data.node.band === "main" && node.id !== moved.id)
        .sort((left, right) => centre(left) - centre(right));
      const next = row.find((node) => centre(node) > centre(moved));
      setDragging(false);
      editing.onMove(moved.id, next === undefined ? null : next.id);
    },
    dragOver: (event: DragEvent<HTMLDivElement>) => {
      event.preventDefault();
      event.dataTransfer.dropEffect = "copy";
    },
    drop: (event: DragEvent<HTMLDivElement>) => {
      // The canvas says where the drop landed; the editor reads what it is and what it becomes.
      const position = screenToFlowPosition({ x: event.clientX, y: event.clientY });
      if (
        editing.onDrop(
          event.dataTransfer,
          Number.isFinite(mainTop) && position.y < mainTop ? "above_pipeline" : "pipeline",
        )
      ) {
        event.preventDefault();
      }
    },
  };
}

/** What each open card's settings say about its level: its siblings' numbers and its predecessor. */
function detailContextsOf(
  graph: WorkflowGraph,
  catalogue: ProcessCatalogue,
  opened: ReadonlySet<string>,
  axes: ReadonlyMap<string, PlacementAxes>,
): ReadonlyMap<string, Omit<DetailContext, "promptSections">> {
  const contexts = new Map<string, Omit<DetailContext, "promptSections">>();
  for (const id of opened) {
    const node = graph.nodes.find((candidate) => candidate.id === id);
    if (node === undefined) {
      continue;
    }
    const siblings = graph.nodes.filter((candidate) => candidate.parentId === node.parentId);
    const numbers = new Map(
      siblings.flatMap((sibling): [string, string][] =>
        isPlacementNode(sibling) && sibling.number !== null ? [[sibling.stepKey, sibling.number]] : [],
      ),
    );
    const pipeline = siblings.filter((sibling) => sibling.band === "main" && isPlacementNode(sibling));
    const index = pipeline.findIndex((sibling) => sibling.id === id);
    const previous = index > 0 ? pipeline[index - 1] : undefined;
    contexts.set(id, {
      catalogue,
      numberOf: (stepKey) => numbers.get(stepKey) ?? null,
      previousStep: previous !== undefined && isPlacementNode(previous) ? previous.stepKey : null,
      axes: axes.get(id) ?? null,
    });
  }
  return contexts;
}

/** The height that fills the window below `element`, followed as the window resizes. */
function usePageHeight(element: HTMLElement | null): number {
  const [height, setHeight] = useState<number>(GRAPH_VIEWPORT.pageMinHeight);
  useLayoutEffect(() => {
    if (element === null) {
      return undefined;
    }
    // Measured where the page is scrolled to its top, so scrolling does not resize it.
    const scroller = scrollPaneOf(element);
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

/** The boxes of the nodes outside any frame: together they are the whole graph. */
function topLevelBoxes(graph: WorkflowGraph, boxes: ReadonlyMap<string, NodeBox>): NodeBox[] {
  return graph.nodes.flatMap((node) => {
    const box = node.parentId === null ? boxes.get(node.id) : undefined;
    return box === undefined ? [] : [box];
  });
}
