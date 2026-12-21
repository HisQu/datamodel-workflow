import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ItemVersion } from "../../../api/content/itemsApi";
import { listItemTerms } from "../../../api/content/typePresentations";
import { useLoad } from "../../../shared/loading/useLoad";
import SourceView from "../../../ui/content/source/SourceView";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import OntologyEntityDetails from "../viewer/OntologyEntityDetails";
import OntologyViewer from "../viewer/OntologyViewer";
import { buildOntologyViewerModel } from "../viewer/ontologyModel";
import { ONTOLOGY_ENTITY_TYPES, type OntologyDisplayMode, type OntologyViewerPane } from "../viewer/types";

/**
 * The `data_model` viewer (#287): the terms an ontology module or shapes graph declares at the exact version the item
 * page shows, read without a project, in the Data model page's viewer, its Turtle one tab away. Read-only: a term's
 * proposals stay on the Data model page, which reads the whole model.
 */
export default function ItemDataModel({ item }: { item: ItemVersion }) {
  const { t, i18n } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listItemTerms(item.reference, signal), [item.reference]);
  const { state, reload } = useLoad(load);
  const [displayMode, setDisplayMode] = useState<OntologyDisplayMode>("structured");
  const [pane, setPane] = useState<OntologyViewerPane | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const turtle = <SourceView label={item.name} language="turtle" value={item.text} presentation="full" />;
  const model = useMemo(
    () =>
      state.status === "loaded"
        ? buildOntologyViewerModel(
            { version: state.value.reference, terms: state.value.terms },
            i18n.language,
            "oneGraph",
          )
        : null,
    [state, i18n.language],
  );
  // A failed read keeps the stored Turtle in reach.
  if (model === null)
    return (
      <>
        <LoadStatus
          state={state}
          loadingLabel={t("ontologyViewer.loading")}
          loadingClassName="py-10"
          onRetry={reload}
        />
        {state.status === "failed" ? turtle : null}
      </>
    );
  // It opens on the first kind of term the graph declares; a shapes graph's shapes, and a graph without terms, say
  // where their text is.
  const declared = ONTOLOGY_ENTITY_TYPES.find((type) => model.entitiesByType[type].length > 1);
  // The tab reads the tree's rows, the notices the served terms: a graph declaring only the root has a term, no row.
  const none = state.status === "loaded" && state.value.terms.length === 0;
  const note =
    item.kind === "shapes"
      ? t(none ? "ontologyViewer.shapesWithoutTerms" : "ontologyViewer.shapesUnderTurtle")
      : none
        ? t("ontologyViewer.noTermsInGraph")
        : null;
  const viewer = (
    <OntologyViewer
      model={model}
      failingIris={null}
      rawPanel={turtle}
      displayMode={displayMode}
      entityType={pane ?? declared ?? "classes"}
      selectedEntityIri={selected}
      storageScope={`ontologyViewer:item:${item.reference}`}
      onDisplayModeChange={setDisplayMode}
      onEntityTypeChange={(next) => {
        setPane(next);
        setSelected(null);
      }}
      onSelectEntity={(iri, next) => {
        setSelected(iri);
        if (next !== undefined) setPane(next);
      }}
      renderTermDetails={(entity, lookup) => <OntologyEntityDetails entity={entity} lookup={lookup} />}
    />
  );
  return note === null ? (
    viewer
  ) : (
    <div className="space-y-2">
      <p className="app-text-muted text-sm">{note}</p>
      {viewer}
    </div>
  );
}
