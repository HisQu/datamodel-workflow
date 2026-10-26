import type { EdgeProps } from "@xyflow/react";
import type { PortFlowEdge } from "./flowElements";

/**
 * An edge drawn along the layout's route from its output port to its input port
 * (`edgeRoutes`). React Flow's own handle positions are ignored: it measures them once and
 * divides by its own zoom only, so under any other scaling they drift off the cards. The
 * `data-` attributes name both ends for the browser check that ends meet their ports.
 */
export function PortEdge({ id, data, markerEnd, source, target, sourceHandleId, targetHandleId }: EdgeProps<PortFlowEdge>) {
  if (data === undefined) {
    return null;
  }
  return (
    <path
      id={id}
      className="react-flow__edge-path"
      d={data.route.path}
      fill="none"
      markerEnd={markerEnd}
      data-source-node={source}
      data-source-port={sourceHandleId ?? undefined}
      data-target-node={target}
      data-target-port={targetHandleId ?? undefined}
    />
  );
}
