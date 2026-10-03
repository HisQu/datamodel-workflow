import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import OntologyViewer from "../ontology/viewer/OntologyViewer";
import type { OntologyDisplayMode, OntologyViewerPane } from "../ontology/viewer/types";
import { useUiTranslation } from "../i18n/useUiTranslation";

export default function OntologyPane({ projectId, closure, term, onTerm }: {
  projectId: string; closure?: string; term?: string; onTerm: (iri: string) => void;
}) {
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
      onDisplayModeChange={setMode} onEntityTypeChange={setKind} onSelectEntity={onTerm}
      t={t} />
  </div>;
}
