import type { SourceDocument } from "../../../../api/content/sourcesApi";
import type { RegestView } from "../../../../api/knowledgeData/regestApi";
import type { EvidenceMark } from "../../../annotation/textEvidence";

/** Geometry selects a display column only; graph edges retain semantic ownership. */
export function adaptRegest(view: RegestView, document: Pick<SourceDocument, "ref" | "metadata">) {
  const parents = new Set(view.sources.flatMap((source) => source.parents));
  const leaves = view.sources.filter((source) => !parents.has(source.key));
  const parts = leaves.map((source) => ({ segmentPath: source.key, segmentType: "", text: source.text, start: source.start ?? 0, end: source.end ?? Array.from(source.text).length }));
  const nodes = view.nodes.map((node, index) => ({ ...node, number: index + 1, title: `#${String(index + 1)}${node.label === null ? "" : ` ${node.label}`}` }));
  const sourceKeys = new Set(view.sources.map((source) => source.key));
  const marks: EvidenceMark[] = nodes.flatMap((node) => node.anchors.flatMap((anchor) => anchor.status === "placed" && anchor.source !== null && sourceKeys.has(anchor.source) && anchor.start !== null && anchor.end !== null
    ? [{ key: node.key, start: anchor.start, end: anchor.end, label: node.title }] : []));
  const byPart = new Map(parts.map((part) => [part.segmentPath, nodes.filter((node) => {
    const anchor = node.anchors.find((anchor) => anchor.status === "placed" && anchor.start !== null && parts.some((part) => part.start <= anchor.start! && anchor.start! < part.end));
    return anchor?.start != null && parts.find((part) => part.start <= anchor.start! && anchor.start! < part.end) === part;
  })]));
  const placed = new Set([...byPart.values()].flat().map((node) => node.key));
  return { document: { ...document, fullText: view.sources.find((source) => source.parents.length === 0)?.text ?? "", segments: parts }, nodes, marks, byPart, unplaced: nodes.filter((node) => !placed.has(node.key)) };
}
