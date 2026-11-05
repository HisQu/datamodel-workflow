import { useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import type { RegestView } from "../../../../api/knowledgeData/regestApi";
import { AskInChatButton, type ChatReference } from "../../../chatReferences";
import DocumentParts, { type DrawnAnnotations } from "../parts/DocumentParts";
import { adaptRegest } from "./regestProjection";

/** Plain graph details: each node once; shared and cyclic relationships are links, never a tree. */
export default function ProjectedRegest({ view, document, annotations, askInProject, askWith }: {
  view: RegestView; document: Pick<SourceDocument, "ref" | "metadata">; annotations: DrawnAnnotations | null;
  askInProject: string | undefined; askWith: Omit<ChatReference, "quote"> | null;
}) {
  const { t } = useTranslation();
  const shown = useMemo(() => adaptRegest(view, document), [view, document]);
  const container = useRef<HTMLDivElement>(null);
  const [pointed, point] = useState<readonly string[] | null>(null);
  const [selected, select] = useState<readonly string[]>([]);
  const focus = { highlighted: new Set(pointed ?? selected), selected: new Set(selected), onPoint: point, onSelect: (keys: readonly string[]) => {
    select(selected.length === keys.length && keys.every((key) => selected.includes(key)) ? [] : keys);
    requestAnimationFrame(() => {
      container.current?.querySelector(`[data-statements=${JSON.stringify(keys[0] ?? "")}]`)?.scrollIntoView({ block: "nearest" });
      container.current?.querySelector(".app-evidence-highlighted")?.scrollIntoView({ block: "nearest" });
    });
  } };
  const labels = new Map(view.labels);
  for (const triple of view.triples) {
    if (["http://www.w3.org/2000/01/rdf-schema#label", "http://www.w3.org/2004/02/skos/core#prefLabel"].includes(triple.predicate.value) && "lexical_form" in triple.object && "value" in triple.subject) labels.set(triple.subject.value, triple.object.lexical_form);
  }
  const name = (key: string) => labels.get(key) ?? t("sources.document.regest.unnamed");
  const value = (term: RegestView["triples"][number]["object"]) => "lexical_form" in term ? term.lexical_form : name("value" in term ? term.value : `_:${term.label}`);
  const lines = (nodes: typeof shown.nodes) => <ul className="space-y-1 text-sm">{nodes.map((node) => <li key={node.key} data-statements={node.key} className={focus.highlighted.has(node.key) ? "app-evidence-focused" : undefined} onMouseEnter={() => { point([node.key]); }} onMouseLeave={() => { point(null); }}>
    <button type="button" className="app-link" aria-pressed={focus.selected.has(node.key)} onClick={() => { focus.onSelect([node.key]); }}>{node.title}</button>
    {focus.selected.has(node.key) && askInProject !== undefined ? <AskInChatButton projectId={askInProject} subject={{ reference: node.key, name: node.title }} /> : null}
    <dl>{node.members.map((triple, index) => <div key={index}><dt>{name(triple.predicate.value)}</dt><dd>{value(triple.subject)} · {value(triple.object)}</dd></div>)}</dl>
    {view.relations.filter((edge) => edge.source === node.key && shown.nodes.some((node) => node.key === edge.target)).map((edge) => <p key={`${edge.predicate}:${edge.target}`}>{edge.label ?? name(edge.predicate)} <button type="button" className="app-link" onClick={() => { focus.onSelect([edge.target]); }}>{shown.nodes.find((node) => node.key === edge.target)?.title}</button></p>)}
  </li>)}</ul>;
  return <div ref={container} onKeyDown={(event) => { if (event.key === "Escape") select([]); }}>
    <DocumentParts document={shown.document} annotations={annotations} evidence={{ marks: shown.marks, ...focus }} asides={new Map([...shown.byPart].map(([key, nodes]) => [key, lines(nodes)]))} projected askInProject={askInProject} askWith={askWith} />
    {shown.unplaced.length === 0 ? null : <section><h4>{t("sources.document.regest.unplaced")}</h4>{lines(shown.unplaced)}</section>}
  </div>;
}
