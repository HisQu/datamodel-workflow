import { useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import type { RegestDocument, RegestView } from "../../../../api/knowledgeData/regestApi";
import { RDF_TYPE } from "../../../../shared/rdf/nTriples";
import { iriLocalName } from "../../../../shared/references/shortReferences";
import Chip from "../../../../ui/feedback/Chip";
import type { EvidenceFocus } from "../../../annotation";
import { AskInChatButton, type ChatReference } from "../../../chatReferences";
import DocumentParts, { type DrawnAnnotations } from "../parts/DocumentParts";
import { adaptRegest } from "./regestProjection";
import { RegestCounts } from "./RegestHeader";

/** Plain graph details: each node once; shared and cyclic relationships are links, never a tree. */
export default function ProjectedRegest({ view, document, annotations, askInProject, askWith }: {
  view: RegestDocument; document: Pick<SourceDocument, "ref" | "metadata">; annotations: DrawnAnnotations | null;
  askInProject: string | undefined; askWith: Omit<ChatReference, "quote"> | null;
}) {
  const { t } = useTranslation();
  const shown = useMemo(() => adaptRegest(view, document), [view, document]);
  const statements = shown.nodes.filter((node) => node.roles.includes("statement"));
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
  return <div ref={container} onKeyDown={(event) => { if (event.key === "Escape") select([]); }}>
    <RegestCounts summary={{ texts: shown.document.segments.length, statements: statements.length, accepted: statements.filter((node) => node.source !== null).length, proposed: 0, years: null }} />
    <DocumentParts document={shown.document} names={shown.names} annotations={annotations} evidence={{ marks: shown.marks, ...focus }} asides={new Map([...shown.byPart].map(([key, nodes]) => [key, <ProjectedDetails key={key} nodes={nodes} allNodes={shown.nodes} focus={focus} askInProject={askInProject} />]))} projected askInProject={askInProject} askWith={askWith} />
    {shown.unplaced.length === 0 ? null : <section><h4>{t("sources.document.regest.unplaced")}</h4><ProjectedDetails nodes={shown.unplaced} allNodes={shown.nodes} focus={focus} askInProject={askInProject} /></section>}
  </div>;
}

type Nodes = ReturnType<typeof adaptRegest>["nodes"];
function ProjectedDetails({ nodes, allNodes, focus, askInProject }: {
  nodes: Nodes; allNodes: Nodes; focus: EvidenceFocus; askInProject: string | undefined;
}) {
  return <ul className="space-y-1 text-sm">{nodes.map((node) => {
  const labels = new Map(node.labels);
  const name = (key: string) => labels.get(key) ?? iriLocalName(key);
  const value = (term: RegestView["triples"][number]["object"]) => "lexical_form" in term ? term.lexical_form : name("value" in term ? term.value : `_:${term.label}`);
  return <li key={node.key} data-statements={node.key} className={focus.highlighted.has(node.key) ? "app-evidence-focused" : undefined} onMouseEnter={() => { focus.onPoint([node.key]); }} onMouseLeave={() => { focus.onPoint(null); }}>
    <button type="button" className="app-link" aria-pressed={focus.selected.has(node.key)} onClick={() => { focus.onSelect([node.key]); }}>#{node.number} {node.kinds.map((kind) => <Chip key={kind}>{kind}</Chip>)}</button>
    {focus.selected.has(node.key) && askInProject !== undefined ? <AskInChatButton projectId={askInProject} subject={{ reference: node.source ?? node.key, name: node.title }} /> : null}
    <dl>{node.members.filter((triple) => triple.predicate.value !== RDF_TYPE).map((triple, index) => <div key={index}><dt className="inline">{name(triple.predicate.value)} · </dt><dd className="inline">{value(triple.object)}</dd></div>)}</dl>
    {node.relations.filter((edge) => edge.source === node.key && allNodes.some((node) => node.key === edge.target)).map((edge) => <p key={`${edge.predicate}:${edge.target}`}>{edge.label ?? name(edge.predicate)} <button type="button" className="app-link" onClick={() => { focus.onSelect([edge.target]); }}>{allNodes.find((node) => node.key === edge.target)?.title}</button></p>)}
  </li>; })}</ul>;
}
