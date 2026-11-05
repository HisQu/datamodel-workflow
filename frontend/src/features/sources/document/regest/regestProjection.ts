import type { SourceDocument } from "../../../../api/content/sourcesApi";
import type { RegestDocument } from "../../../../api/knowledgeData/regestApi";
import type { EvidenceMark } from "../../../annotation/textEvidence";

/** Geometry selects a display column only; graph edges retain semantic ownership. */
export function adaptRegest(input: RegestDocument, document: Pick<SourceDocument, "ref" | "metadata">) {
  const view = { sources: [...new Map(input.views.flatMap(({ view }) => view.sources).map((source) => [source.key, source])).values()] };
  const parents = new Set(view.sources.flatMap((source) => source.parents));
  const leaves = view.sources.filter((source) => !parents.has(source.key));
  const parts = (leaves.length === 0 ? view.sources : leaves).map((source) => ({ segmentPath: source.key, segmentType: "", text: source.text, start: source.start ?? 0, end: source.end ?? Array.from(source.text).length })).sort((a, b) => a.start - b.start);
  const nodes = input.views.flatMap(({ source, view }) => view.nodes.map((node) => ({ ...node, source, labels: view.labels, relations: view.relations }))).map((node, index) => ({ ...node, number: index + 1, title: `#${String(index + 1)}${node.label === null ? "" : ` ${node.label}`}` }));
  const sourceKeys = new Set(view.sources.map((source) => source.key));
  const marks: EvidenceMark[] = nodes.flatMap((node) => node.anchors.flatMap((anchor) => anchor.status === "placed" && typeof anchor.source === "string" && sourceKeys.has(anchor.source) && typeof anchor.start === "number" && typeof anchor.end === "number"
    ? [{ key: node.key, start: anchor.start, end: anchor.end, label: node.title }] : []));
  const partOf = (node: (typeof nodes)[number]) => node.anchors.flatMap((anchor) => {
    const start = anchor.start;
    if (anchor.status !== "placed" || typeof start !== "number") return [];
    return parts.filter((part) => part.start <= start && start < part.end).slice(0, 1);
  })[0];
  const byPart = new Map(parts.flatMap((part) => {
    const here = nodes.filter((node) => partOf(node) === part);
    return here.length === 0 ? [] : [[part.segmentPath, here] as const];
  }));
  const placed = new Set([...byPart.values()].flat().map((node) => node.key));
  return { document: { ...document, fullText: view.sources.find((source) => source.parents.length === 0)?.text ?? parts[0]?.text ?? "", segments: parts }, nodes, marks, byPart, unplaced: nodes.filter((node) => !placed.has(node.key)) };
}
