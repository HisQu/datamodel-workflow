import { useEffect, useState } from "react";
import type { components } from "../api/schema.generated";
import { useUiTranslation } from "../i18n/useUiTranslation";
import OntologyViewer from "./viewer/OntologyViewer";
import type { OntologyDisplayMode, OntologyEntityType, OntologyViewerPane } from "./viewer/types";

type Ready = components["schemas"]["ModelReviewReady"];
type OntologyPin = components["schemas"]["OntologyPin"];

/** The existing read-only viewer over the server's exact parsed candidate graph. */
export default function CandidateOntology({ graph, reference, snapshot, selectedIri, onSelect, onOpenOntology }: {
  graph: Ready["graph"]; reference: Ready["reference"]; snapshot: Ready["snapshot"];
  selectedIri?: string; onSelect?: (iri: string, type: OntologyEntityType) => void;
  onOpenOntology?: (pin: OntologyPin) => void;
}) {
  const { t } = useUiTranslation();
  const [displayMode, setDisplayMode] = useState<OntologyDisplayMode>("structured");
  const [entityType, setEntityType] = useState<OntologyViewerPane>("classes");
  const [selected, setSelected] = useState<string | null>(null);
  const selectedType = Object.values(graph.entities).flat().find(entity => entity.iri === selectedIri)?.type;
  useEffect(() => { if (selectedType) setEntityType(selectedType); }, [selectedIri, selectedType]);
  function select(iri: string, suppliedType?: OntologyEntityType) {
    const type = suppliedType ?? Object.values(graph.entities).flat().find(entity => entity.iri === iri)?.type;
    if (!type) return;
    setSelected(iri);
    if (entityType !== "relations") setEntityType(type);
    onSelect?.(iri, type);
    onOpenOntology?.({ view: "ontology", result_reference: reference, release_sha256: snapshot.closure_sha256, term_iri: iri });
  }
  return <OntologyViewer model={{ entitiesByType: graph.entities }} rawTtl={graph.content}
    warnings={graph.warnings} title={t("modelReview.candidate")}
    sourceLabel={t("modelReview.candidateSource", { hash: graph.sha256 })}
    displayMode={displayMode} entityType={entityType} selectedEntityIri={selectedIri ?? selected}
    storageScope={`model-review:${JSON.stringify(reference)}`} onDisplayModeChange={setDisplayMode}
    onEntityTypeChange={setEntityType} onSelectEntity={select} t={t} />;
}
