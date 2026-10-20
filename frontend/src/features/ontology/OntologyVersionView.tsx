import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { listOntologyTerms, type OntologyModule, type OntologyTermListing } from "../../api/content/ontologyApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import ModuleList from "./browse/ModuleList";
import ModuleTurtle from "./browse/ModuleTurtle";
import TermSearch from "./browse/TermSearch";
import type { OntologySelection } from "./ontologySelection";
import TermDetailCard from "./term/TermDetailCard";
import { buildOntologyViewerModel, entityTypeOfKind } from "./viewer/ontologyModel";
import OntologyViewer from "./viewer/OntologyViewer";

interface OntologyVersionViewProps {
  projectId: string;
  /** The commit of the model version shown. */
  commit: string;
  /** Proposals apply to the latest version, so only it offers them. */
  isLatest: boolean;
  selection: OntologySelection;
  onSelectionChange: (next: OntologySelection) => void;
  storageScope: string;
}

interface VersionTerms {
  /** Every module of the version, and all their terms. */
  readonly whole: OntologyTermListing;
  /** The terms shown: of the chosen module, or `whole`. */
  readonly shown: OntologyTermListing;
}

async function readVersionTerms(projectId: string, commit: string, moduleId: string | null, signal: AbortSignal): Promise<VersionTerms> {
  const whole = await listOntologyTerms(projectId, commit, null, signal);
  const known = moduleId !== null && whole.modules.some((module) => module.itemId === moduleId);
  return { whole, shown: known ? await listOntologyTerms(projectId, commit, moduleId, signal) : whole };
}

/** One model version: its modules, term search, the term trees and one term's details. */
export default function OntologyVersionView({ projectId, commit, isLatest, selection, onSelectionChange, storageScope }: OntologyVersionViewProps) {
  const { t, i18n } = useTranslation();
  const moduleId = selection.module;
  const load = useCallback((signal: AbortSignal) => readVersionTerms(projectId, commit, moduleId, signal), [projectId, commit, moduleId]);
  const { state, reload } = useLoad(load);
  const shown = state.status === "loaded" ? state.value.shown : null;
  const model = useMemo(() => (shown === null ? null : buildOntologyViewerModel(shown, i18n.language)), [shown, i18n.language]);

  if (state.status === "loading") {
    return <LoadingIndicator label={t("ontologyViewer.loading")} className="py-10" />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} />;
  }
  if (model === null) {
    return null;
  }
  const { whole } = state.value;
  const chosenModule = whole.modules.find((module) => module.itemId === moduleId) ?? null;
  const selectedCard = whole.terms.find((term) => term.iri === selection.termIri) ?? null;
  const turtleModule: OntologyModule | null =
    chosenModule ?? whole.modules.find((module) => module.reference === selectedCard?.module) ?? whole.modules[0] ?? null;
  // A linked term opens in the tree of its kind.
  const pane = selectedCard !== null && selection.pane !== "relations" ? entityTypeOfKind(selectedCard.kind) : selection.pane;
  const select = (termIri: string, nextPane = pane) => {
    onSelectionChange({ ...selection, version: commit, termIri, pane: nextPane });
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <ModuleList
          modules={whole.modules}
          chosenModuleId={chosenModule?.itemId ?? null}
          onChoose={(module) => {
            onSelectionChange({ ...selection, version: commit, module });
          }}
        />
        <TermSearch
          projectId={projectId}
          commit={commit}
          onPick={(term) => {
            select(term.iri, entityTypeOfKind(term.kind));
          }}
        />
      </div>
      <OntologyViewer
        model={model}
        rawPanel={<ModuleTurtle module={turtleModule} />}
        displayMode={selection.displayMode}
        entityType={pane}
        selectedEntityIri={selection.termIri}
        storageScope={`ontologyViewer:${storageScope}:${commit}`}
        onDisplayModeChange={(displayMode) => {
          onSelectionChange({ ...selection, version: commit, displayMode });
        }}
        onEntityTypeChange={(nextPane) => {
          onSelectionChange({ ...selection, version: commit, pane: nextPane, termIri: null });
        }}
        onSelectEntity={(termIri, nextPane) => {
          select(termIri, nextPane);
        }}
        renderTermDetails={(entity, lookup) => (
          <TermDetailCard
            key={`${commit}:${entity.iri}`}
            projectId={projectId}
            commit={commit}
            iri={entity.iri}
            canPropose={isLatest}
            knownIris={whole.terms.map((term) => term.iri)}
            modules={whole.modules}
            lookup={lookup}
          />
        )}
      />
    </div>
  );
}
