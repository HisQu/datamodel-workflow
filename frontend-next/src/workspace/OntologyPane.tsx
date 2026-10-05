import type { InternalLinkEvent } from "../ui/internalLink";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import OntologyViewer from "../ontology/viewer/OntologyViewer";
import type { OntologyDisplayMode, OntologyViewerPane } from "../ontology/viewer/types";
import { useUiTranslation } from "../i18n/useUiTranslation";
import { useAuth } from "../auth";
import type { ArtifactRef } from "../threads/threadTypes";
import CandidateOntology from "../ontology/CandidateOntology";
import { useModelReview } from "../ontology/useModelReview";

type Props = {
  projectId: string; closure?: string; term?: string; reference?: ArtifactRef; onTerm: (iri: string, event?: InternalLinkEvent) => void;
};

export default function OntologyPane(props: Props) {
  return props.reference ? <CandidatePane {...props} reference={props.reference} /> : <BaselinePane {...props} />;
}

function CandidatePane({ reference, closure, term, onTerm }: Props & { reference: ArtifactRef }) {
  const { account } = useAuth();
  const { t } = useUiTranslation();
  const preview = useModelReview(reference, account?.id ?? "");
  if (reference.kind !== "model") return <p role="alert">{t("modelReview.identityError")}</p>;
  if (preview.isPending) return <p>{t("common.loading")}</p>;
  if (preview.error) return <p role="alert">{preview.error.message}</p>;
  if (preview.data.status !== "ready") return <p role="alert">{t(`modelReview.unavailable.${preview.data.reason}`)}</p>;
  if (closure && closure !== preview.data.snapshot.closure_sha256) return <p role="alert">{t("modelReview.identityError")}</p>;
  return <CandidateOntology graph={preview.data.graph} reference={preview.data.reference}
    snapshot={preview.data.snapshot} selectedIri={term} onSelect={(iri, _type, event) => event ? onTerm(iri, event) : onTerm(iri)} />;
}

function BaselinePane({ projectId, closure, term, onTerm }: Props) {
  const { t } = useUiTranslation();
  const [mode, setMode] = useState<OntologyDisplayMode>("structured");
  const [kind, setKind] = useState<OntologyViewerPane>("classes");
  const [module, setModule] = useState("combined");
  const preview = useQuery({
    queryKey: ["ontology-preview", projectId, closure, module],
    queryFn: async ({ signal }) => requireData(await api.GET("/api/datamodel/core-preview", {
      params: { query: { project_id: projectId, module_id: module, closure_sha256: closure } }, signal,
    })),
  });
  if (preview.isPending) return <p className="pane-empty">{t("ontologyViewer.core.loading")}</p>;
  if (preview.error) return <p className="pane-empty" role="alert">{preview.error.message}</p>;
  if (!preview.data.enabled) return <p className="pane-empty">{t("ontologyViewer.core.notConfigured")}</p>;
  const data = preview.data;
  return <div className="ontology-pane">
    <select className="app-input" aria-label={t("ontologyViewer.core.module")} value={module} onChange={event => setModule(event.target.value)}>
      <option value="combined">{t("ontologyViewer.core.combined")}</option>{data.modules.map(item => <option key={item.id} value={item.id}>{item.id}</option>)}
    </select>
    <OntologyViewer model={data.selected.model} rawTtl={data.selected.raw_ttl} displayMode={mode} entityType={kind}
      selectedEntityIri={term ?? null} storageScope={`${projectId}:${data.closure_sha256}:${module}`}
      onDisplayModeChange={setMode} onEntityTypeChange={setKind} onSelectEntity={(iri, _type, event) => event ? onTerm(iri, event) : onTerm(iri)}
      t={t} />
  </div>;
}
