import { Handle, Position } from "@xyflow/react";
import type { CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import { classNames } from "../../../ui/styles/classNames";
import { CARD, type CardGeometry, type Point } from "../model/cardGeometry";
import type { GraphNode, GraphPort } from "../model/workflowGraph";
import { THEN_HANDLES } from "./flowElements";
import { portLabel, portTooltip } from "./nodeText";

/**
 * A card's named ports, each at the place its geometry gives (`cardGeometry`): inputs
 * filled from above as tabs on the top edge, inputs filled by an earlier step and outputs
 * as rows on the sides, an input's outputs as dots on its bottom edge. Each port is a
 * React Flow handle, so its edge belongs to it; an output no later step uses is hollow.
 * `data-port` marks the visible port for the browser check that edges end on their ports.
 */
/** `connectable`: in the editor, a binding is dragged from an output part to an input slot. */
export function NodePorts({ node, geometry, connectable = false }: { node: GraphNode; geometry: CardGeometry; connectable?: boolean }) {
  return (
    <>
      <ThenHandles width={geometry.width} y={geometry.thenY} />
      {geometry.left.map((row, index) => (
        <SideRow key={row.port.id} node={node} port={row.port} y={row.y} side="left" cardWidth={geometry.width} shared={geometry.right[index] !== undefined} connectable={connectable} />
      ))}
      {geometry.right.map((row, index) => (
        <SideRow key={row.port.id} node={node} port={row.port} y={row.y} side="right" cardWidth={geometry.width} shared={geometry.left[index] !== undefined} connectable={connectable} />
      ))}
      {geometry.tabs.map((tab) => (
        <TopTab key={tab.port.id} node={node} port={tab.port} x={tab.x} width={tab.width} connectable={connectable} />
      ))}
      {geometry.bottom.map((dot) => (
        <BottomDot key={dot.port.id} node={node} port={dot.port} at={{ x: dot.x, y: geometry.height }} connectable={connectable} />
      ))}
    </>
  );
}

/** Outputs of an open frame, on its bottom edge. */
export function FramePorts({ node, anchors }: { node: GraphNode; anchors: ReadonlyMap<string, Point> }) {
  return (
    <>
      {node.ports.map((port) => {
        const at = anchors.get(port.id);
        return at === undefined ? null : <BottomDot key={port.id} node={node} port={port} at={at} />;
      })}
    </>
  );
}

/** Where `then` arrows meet the card: its sides at header height. Not drawn. */
export function ThenHandles({ width, y }: { width: number; y: number }) {
  return (
    <>
      <Handle type="target" id={THEN_HANDLES.in} position={Position.Left} isConnectable={false} className="app-flow-handle" style={at({ x: 0, y })} />
      <Handle type="source" id={THEN_HANDLES.out} position={Position.Right} isConnectable={false} className="app-flow-handle" style={at({ x: width, y })} />
    </>
  );
}

/** `shared`: the other side has a port in this row too, so each takes half of it. */
function SideRow({ node, port, y, side, cardWidth, shared, connectable }: { node: GraphNode; port: GraphPort; y: number; side: "left" | "right"; cardWidth: number; shared: boolean; connectable: boolean }) {
  const { t } = useTranslation();
  const hollow = !port.connected;
  const style: CSSProperties = {
    top: y - CARD.portRow / 2,
    height: CARD.portRow,
    width: shared ? cardWidth / 2 - 4 : cardWidth,
    ...(side === "left" ? { left: 0, paddingLeft: CARD.paddingX } : { right: 0, paddingRight: CARD.paddingX }),
  };
  return (
    <>
      <div className={classNames("app-flow-port-row", side === "right" ? "justify-end" : "", hollow ? "app-flow-port-unused" : "")} style={style} title={portTooltip(node, port, t)}>
        {/* The name first and whole; an empty input says so by its hollow dot, its tooltip and to a screen reader. */}
        <span className="app-flow-port-name truncate">{portLabel(node, port, t)}</span>
        {port.direction === "input" && !port.connected ? <span className="sr-only">{t("workflows.node.port.empty")}</span> : null}
      </div>
      <Handle
        type={port.direction === "input" ? "target" : "source"}
        id={port.id}
        position={side === "left" ? Position.Left : Position.Right}
        isConnectable={connectable && port.bindable}
        className={classNames("app-flow-port-dot", hollow ? "app-flow-port-hollow" : "", connectable && port.bindable ? "app-flow-port-bindable" : "")}
        style={at({ x: side === "left" ? 0 : cardWidth, y })}
        title={portTooltip(node, port, t)}
        data-port={port.id}
      />
    </>
  );
}

function TopTab({ node, port, x, width, connectable }: { node: GraphNode; port: GraphPort; x: number; width: number; connectable: boolean }) {
  const { t } = useTranslation();
  return (
    <span className="app-flow-tab" style={{ left: x - width / 2, top: -CARD.tab.rise, width, height: CARD.tab.height }} title={portTooltip(node, port, t)} data-port={port.id}>
      <span className="truncate">{portLabel(node, port, t)}</span>
      <Handle
        type="target"
        id={port.id}
        position={Position.Top}
        isConnectable={connectable && port.bindable}
        className={classNames("app-flow-handle", connectable && port.bindable ? "app-flow-port-bindable" : "")}
        style={at({ x: width / 2, y: 0 })}
      />
    </span>
  );
}

function BottomDot({ node, port, at: point, connectable = false }: { node: GraphNode; port: GraphPort; at: Point; connectable?: boolean }) {
  const { t } = useTranslation();
  // A source's one output needs no name; a sub-workflow's exports do.
  const named = node.kind === "step" || node.kind === "sub_workflow";
  return (
    <>
      <Handle
        type="source"
        id={port.id}
        position={Position.Bottom}
        isConnectable={connectable && port.bindable}
        className={classNames("app-flow-port-dot app-flow-port-read", port.connected ? "" : "app-flow-port-hollow", connectable && port.bindable ? "app-flow-port-bindable" : "")}
        style={at(point)}
        title={portTooltip(node, port, t)}
        data-port={port.id}
      />
      {named ? (
        <span className="app-flow-port-below" style={{ left: point.x + 8, top: point.y + 2 }}>
          {portLabel(node, port, t)}
        </span>
      ) : null}
    </>
  );
}

/** A handle centred on `point`, relative to the card; React Flow's own placement is undone. */
function at(point: Point): CSSProperties {
  return { left: point.x, top: point.y, right: "auto", bottom: "auto", transform: "translate(-50%, -50%)" };
}
