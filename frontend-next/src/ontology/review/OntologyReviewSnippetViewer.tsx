import { useMemo, useState } from "react";
import type { OntologyMergeDecisionState, ReviewSnippetData } from "./types";
import OntologyViewer from "../viewer/OntologyViewer";
import type { OntologyDisplayMode, OntologyEntityType, OntologyViewerPane } from "../viewer/types";
import { isDecisionComplete } from "./ontologyMergeDecisionState";
import type { InternalLinkEvent } from '../../ui/internalLink';

/** The original saved snippet stays read-only while its entity decisions change. */
export default function OntologyReviewSnippetViewer({ data, decisions, t, onSelectSourceEntity, onOpenEntity }: {
  data: ReviewSnippetData;
  decisions: Record<string, OntologyMergeDecisionState>;
  t: (key: string, options?: Record<string, unknown>) => string;
  onSelectSourceEntity?: (iri: string) => void;
  onOpenEntity?: (iri: string, event?: InternalLinkEvent) => void;
}) {
  const [displayMode, setDisplayMode] = useState<OntologyDisplayMode>("structured");
  const [entityType, setEntityType] = useState<OntologyViewerPane>("classes");
  const [selectedEntityIri, setSelectedEntityIri] = useState<string | null>(null);
  const sourceIris = useMemo(() => new Set(data.rows.map(row => row.source.iri)), [data.rows]);
  const unresolvedIris = data.rows.filter(row => !isDecisionComplete(decisions[row.source.iri])).map(row => row.source.iri);
  function select(iri: string, nextType?: OntologyEntityType, event?: InternalLinkEvent) {
    if (nextType) setEntityType(nextType);
    setSelectedEntityIri(iri);
    if (sourceIris.has(iri)) onSelectSourceEntity?.(iri);
    if (event) onOpenEntity?.(iri, event); else onOpenEntity?.(iri);
  }
  return <OntologyViewer model={{ entitiesByType: data.snippet.entities }} rawTtl={data.snippet.content}
    warnings={data.snippet.warnings} title={t("modelMerge.originalSnippet")}
    sourceLabel={data.reference.sha256} compact highlightedEntityIris={unresolvedIris}
    highlightedEntityTitle={t("ontologyReview.merge.openDecisionWarning")}
    displayMode={displayMode} entityType={entityType} selectedEntityIri={selectedEntityIri}
    storageScope={`model-merge:${JSON.stringify(data.reference)}`} onDisplayModeChange={setDisplayMode}
    onEntityTypeChange={type => { setEntityType(type); setSelectedEntityIri(null); }}
    onSelectEntity={select} t={t} />;
}
