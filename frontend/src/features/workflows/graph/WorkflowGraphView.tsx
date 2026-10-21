import { Background, ReactFlow, ReactFlowProvider, useReactFlow, useStore, type AriaLabelConfig } from "@xyflow/react";
import "@xyflow/react/dist/base.css";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { classNames } from "../../../ui/styles/classNames";
import { layoutWorkflowGraph, type NodeBox } from "../model/graphLayout";
import type { WorkflowGraph } from "../model/workflowGraph";
import { flowElements } from "./flowElements";
import { fittedCanvasHeight, graphBounds, GRAPH_VIEWPORT, openingViewport, pageCanvasHeight } from "./graphViewport";
import GraphZoomControls from "./GraphZoomControls";
import { nodeText } from "./nodeText";
import { ExpandableNode, StepNode } from "./ProcessNodes";

const NODE_TYPES = { processStep: StepNode, processExpandable: ExpandableNode };

/** `page`: the canvas fills the window below it; `content`: it is as tall as the graph, within bounds. */
export type CanvasSizing = "page" | "content";

interface WorkflowGraphViewProps {
  graph: WorkflowGraph;
  states: ReadonlyMap<string, StepProgressState>;
  className?: string;
  sizing: CanvasSizing;
  /** In the context view: a line for a step card in place of its detail, by node ID. */
  cardLines?: ReadonlyMap<string, string>;
}

/**
 * The Workflow as a graph (P-14): read-only, with zoom controls beside the canvas. It opens
 * fitted, at a readable zoom at least (`graphViewport`). The nodes' own buttons and links
 * are the keyboard path; the list view says the same in text.
 */
export default function WorkflowGraphView(props: WorkflowGraphViewProps) {
  return (
    <ReactFlowProvider>
      <GraphCanvas {...props} />
    </ReactFlowProvider>
  );
}

function GraphCanvas({ graph, states, className, sizing, cardLines }: WorkflowGraphViewProps) {
  const { t } = useTranslation();
  const { setViewport } = useReactFlow();
  const canvasWidth = useStore((store) => store.width);
  const canvasHeight = useStore((store) => store.height);
  const boxes = useMemo(() => layoutWorkflowGraph(graph), [graph]);
  const bounds = useMemo(() => graphBounds(topLevelBoxes(graph, boxes)), [graph, boxes]);
  const { nodes, edges } = useMemo(
    () =>
      flowElements(graph, boxes, states, (node, state) => {
        const text = nodeText(node, state, t);
        const line = cardLines?.get(node.id);
        return line === undefined ? text : { ...text, detail: line, label: `${text.label}. ${line}` };
      }),
    [graph, boxes, states, t, cardLines],
  );
  const opened = useRef(false);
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

  // Opening or closing a node, or resizing the canvas, changes what fits: open it again,
  // moving there smoothly after the first time.
  useEffect(() => {
    if (bounds === null || canvasWidth === 0 || canvasHeight === 0) {
      return undefined;
    }
    const animate = opened.current && !prefersReducedMotion();
    const frame = window.requestAnimationFrame(() => {
      opened.current = true;
      open(animate);
    });
    return () => {
      window.cancelAnimationFrame(frame);
    };
  }, [bounds, canvasWidth, canvasHeight, open]);

  const style: CSSProperties =
    sizing === "page" ? { height: pageHeight } : { height: fittedCanvasHeight(bounds, canvasWidth), maxHeight: GRAPH_VIEWPORT.maxHeight };
  return (
    <div ref={setCanvas} className={classNames("flex", className)} style={style} role="region" aria-label={t("workflows.graph.label")}>
      <div className="min-w-0 flex-1">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={NODE_TYPES}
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
