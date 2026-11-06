import type { SourceDocument } from "../../../../api/content/sourcesApi";
import type { RegestDocument } from "../../../../api/knowledgeData/regestApi";
import { RDF_TYPE } from "../../../../shared/rdf/nTriples";
import { iriLocalName } from "../../../../shared/references/shortReferences";
import type { EvidenceMark } from "../../../annotation";
import { segmentDisplayName } from "../documentNames";

/** Source ancestry limits display columns; global geometry places spans within them. */
export function adaptRegest(input: RegestDocument, document: Pick<SourceDocument, "ref" | "metadata">) {
  const view = { sources: [...new Map(input.views.flatMap(({ view }) => view.sources).map((source) => [source.key, source])).values()] };
  const parents = new Set(view.sources.flatMap((source) => source.parents));
  const leaves = view.sources.filter((source) => !parents.has(source.key));
  const parts = (leaves.length === 0 ? view.sources : leaves).map((source) => ({ segmentPath: source.key, segmentType: "", text: source.text, start: source.start ?? 0, end: source.end ?? Array.from(source.text).length })).sort((a, b) => a.start - b.start);
  const metadata = new Map<string, Map<string, string>>();
  for (const { view } of input.views) for (const triple of view.triples) {
    if (!("lexical_form" in triple.object)) continue;
    const key = "value" in triple.subject ? triple.subject.value : `_:${triple.subject.label}`;
    const fields = metadata.get(key) ?? new Map<string, string>();
    fields.set(triple.predicate.value, triple.object.lexical_form);
    metadata.set(key, fields);
  }
  const names = new Map(parts.flatMap((part) => {
    const fields = metadata.get(part.segmentPath), terms = "https://w3id.org/hisqu/dmw/terms#";
    const kind = fields?.get(`${terms}segmentType`), ordinal = fields?.get(`${terms}ordinal`);
    return kind === undefined ? [] : [[part.segmentPath, segmentDisplayName(`${kind}${ordinal === undefined ? "" : ` ${ordinal}`}`)] as const];
  }));
  const nodes = input.views.flatMap(({ source, view }) => view.nodes.map((node) => ({ ...node, source, labels: view.labels, relations: view.relations }))).map((node, index) => {
    const labels = new Map(node.labels);
    const types = [...new Set(node.members.flatMap((triple) => triple.predicate.value === RDF_TYPE && "value" in triple.object ? [labels.get(triple.object.value) ?? iriLocalName(triple.object.value)] : []))];
    const kinds = types.length > 0 ? types : node.label === null ? [] : [node.label];
    return { ...node, kinds, number: index + 1, title: `#${String(index + 1)}${kinds.length === 0 ? "" : ` ${kinds.join(", ")}`}` };
  });
  const sources = new Map(view.sources.map((source) => [source.key, source]));
  const ancestors = new Map(parts.map((part) => {
    const keys = new Set<string>(), pending = [part.segmentPath];
    while (pending.length > 0) {
      const key = pending.pop();
      if (key === undefined || keys.has(key)) continue;
      keys.add(key);
      pending.push(...sources.get(key)?.parents ?? []);
    }
    return [part.segmentPath, keys] as const;
  }));
  const partsFor = (anchor: (typeof nodes)[number]["anchors"][number]) => {
    const source = anchor.source;
    return anchor.status !== "placed" || typeof source !== "string" || !sources.has(source)
      ? [] : parts.filter((part) => ancestors.get(part.segmentPath)?.has(source));
  };
  const marks: EvidenceMark[] = nodes.flatMap((node) => node.anchors.flatMap((anchor) => {
    const { start, end } = anchor;
    if (typeof start !== "number" || typeof end !== "number") return [];
    return partsFor(anchor).filter((part) => start < part.end && end > part.start).map((part) => ({ key: node.key, start, end, label: node.title, segmentPath: part.segmentPath }));
  }));
  const partOf = (node: (typeof nodes)[number]) => node.anchors.flatMap((anchor) => {
    const start = anchor.start;
    if (anchor.status !== "placed" || typeof start !== "number") return [];
    return partsFor(anchor).filter((part) => part.start <= start && start < part.end).slice(0, 1);
  })[0];
  const byPart = new Map(parts.flatMap((part) => {
    const here = nodes.filter((node) => partOf(node) === part);
    return here.length === 0 ? [] : [[part.segmentPath, here] as const];
  }));
  const placed = new Set([...byPart.values()].flat().map((node) => node.key));
  return { document: { ...document, fullText: view.sources.find((source) => source.parents.length === 0)?.text ?? parts[0]?.text ?? "", segments: parts }, names, nodes, marks, byPart, unplaced: nodes.filter((node) => !placed.has(node.key)) };
}
