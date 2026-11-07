import { useContext, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import type { RegestDocument, RegestView } from "../../../../api/knowledgeData/regestApi";
import { RDF_TYPE } from "../../../../shared/rdf/nTriples";
import { iriLocalName } from "../../../../shared/references/shortReferences";
import Chip from "../../../../ui/feedback/Chip";
import SourceView from "../../../../ui/content/source/SourceView";
import type { EvidenceFocus } from "../../../annotation";
import { AskInChatButton, type ChatReference } from "../../../chatReferences";
import { DetailLevelContext, StatementRow, TermLink } from "../../../knowledgeData";
import DocumentParts, { type DrawnAnnotations } from "../parts/DocumentParts";
import { adaptRegest } from "./regestProjection";
import RegestHeader from "./RegestHeader";
import { sourceTextCount } from "./regestFacts";
import { useRegestReadability } from "./useRegestReadability";

/** Plain graph details: each node once; shared and cyclic relationships are links, never a tree. */
export default function ProjectedRegest({ view, document, annotations, askInProject, askWith }: {
  view: RegestDocument; document: Pick<SourceDocument, "ref" | "metadata">; annotations: DrawnAnnotations | null;
  askInProject: string | undefined; askWith: Omit<ChatReference, "quote"> | null;
}) {
  const { t } = useTranslation();
  const readability = useRegestReadability();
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
    <DetailLevelContext.Provider value={readability.level}>
    <RegestHeader {...readability} summary={{ texts: sourceTextCount(shown.document.segments), statements: statements.length, accepted: statements.filter((node) => node.source !== null).length, proposed: 0, years: null }} />
    <DocumentParts document={shown.document} names={shown.names} annotations={annotations} showEntityAnnotations={readability.entities} evidence={{ marks: shown.marks, ...focus }} asides={new Map([...shown.byPart].map(([key, nodes]) => [key, <ProjectedDetails key={key} nodes={nodes} allNodes={shown.nodes} focus={focus} askInProject={askInProject} />]))} projected askInProject={askInProject} askWith={askWith} />
    {shown.unplaced.length === 0 ? null : <section><h4>{t("sources.document.regest.unplaced")}</h4><ProjectedDetails nodes={shown.unplaced} allNodes={shown.nodes} focus={focus} askInProject={askInProject} /></section>}
    </DetailLevelContext.Provider>
  </div>;
}

type Nodes = ReturnType<typeof adaptRegest>["nodes"];
interface DetailsProps { allNodes: Nodes; focus: EvidenceFocus; askInProject: string | undefined }
function ProjectedDetails({ nodes, ...props }: DetailsProps & { nodes: Nodes }) {
  return <ul className="space-y-1 text-sm">{nodes.map((node) => <ProjectedItem key={node.key} node={node} {...props} />)}</ul>;
}

function ProjectedItem({ node, allNodes, focus, askInProject }: DetailsProps & { node: Nodes[number] }) {
  const { t } = useTranslation();
  const level = useContext(DetailLevelContext);
  const [more, setMore] = useState(false);
  const opened = more || focus.selected.has(node.key);
  const relations = node.relations.filter((edge) => edge.source === node.key && allNodes.some((node) => node.key === edge.target));
  const labels = new Map(node.labels);
  const name = (key: string) => labels.get(key) ?? iriLocalName(key);
  // The graph projection has labels but no data-model commit: TermLink keeps these names plain.
  const termName = (iri: string) => <TermLink iri={iri} commit={null} cards={null}>{name(iri)}</TermLink>;
  const value = (term: RegestView["triples"][number]["object"]) => "lexical_form" in term ? term.lexical_form : "value" in term ? termName(term.value) : name(`_:${term.label}`);
  return <li key={node.key} data-statements={node.key} className={focus.highlighted.has(node.key) ? "app-evidence-focused" : undefined} onMouseEnter={() => { focus.onPoint([node.key]); }} onMouseLeave={() => { focus.onPoint(null); }}>
    <button type="button" className="app-link" aria-pressed={focus.selected.has(node.key)} onClick={() => { focus.onSelect([node.key]); }}>#{node.number} {node.kinds.map((kind) => <Chip key={kind}>{kind}</Chip>)}</button>
    {focus.selected.has(node.key) && askInProject !== undefined ? <AskInChatButton projectId={askInProject} subject={{ reference: node.source ?? node.key, name: node.title }} /> : null}
    <dl className="grid grid-cols-[max-content_minmax(0,1fr)] gap-x-3 gap-y-0.5">{node.members.filter((triple) => triple.predicate.value !== RDF_TYPE).map((triple, index) => <StatementRow key={index} property={termName(triple.predicate.value)}>{value(triple.object)}</StatementRow>)}</dl>
    {level !== "essentials" || relations.length === 0 ? null : <button type="button" className="app-link text-xs" aria-expanded={opened} onClick={() => { if (focus.selected.has(node.key)) focus.onSelect([node.key]); setMore(!opened); }}>{t("sources.document.regest.more")}</button>}
    {level === "essentials" && !opened ? null : relations.map((edge) => <p key={`${edge.predicate}:${edge.target}`}>{edge.label ?? name(edge.predicate)} <button type="button" className="app-link" onClick={() => { focus.onSelect([edge.target]); }}>{allNodes.find((node) => node.key === edge.target)?.title}</button></p>)}
    {level !== "technical" ? null : <div className="app-text-muted break-all text-xs">
      <SourceView label={t("data.abox.technical")} language="plaintext" value={[node.key, ...node.classes, ...node.members.map((triple) => JSON.stringify(triple))].join("\n")} />
      {node.anchors.map((anchor, index) => <p key={index}><code>{anchor.status} {anchor.source} {anchor.start}–{anchor.end} {anchor.target} {anchor.quote}</code></p>)}
    </div>}
  </li>;
}
