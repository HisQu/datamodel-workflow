import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { listOntologyTerms, type OntologyModule, type OntologyTermListing } from "../../api/content/ontologyApi";
import { useLoad } from "../../shared/loading/useLoad";
import ModuleList from "./browse/ModuleList";
import ModuleTurtle from "./browse/ModuleTurtle";
import TermSearch from "./browse/TermSearch";
import type { OntologySelection } from "./ontologySelection";
import TermDetailCard from "./term/TermDetailCard";
import { buildOntologyViewerModel, entityTypeOfKind } from "./viewer/ontologyModel";
import OntologyViewer from "./viewer/OntologyViewer";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";

interface OntologyVersionViewProps {
  projectId: string;
  /** The commit of the model version shown. */
  commit: string;
  /** Proposals apply to the latest version, so only it offers them. */
  isLatest: boolean;
  selection: OntologySelection;
  onSelectionChange: (next: OntologySelection) => void;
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

/** One model version: its modules, term search, the term trees and one term's details; a
 * version without an ontology module says so, rather than showing OWL's empty roots (F77). */
export default function OntologyVersionView({ projectId, commit, isLatest, selection, onSelectionChange }: OntologyVersionViewProps) {
  const { t, i18n } = useTranslation();
  const moduleId = selection.module;
  const load = useCallback((signal: AbortSignal) => readVersionTerms(projectId, commit, moduleId, signal), [projectId, commit, moduleId]);
  const { state, reload } = useLoad(load);
  const shown = state.status === "loaded" ? state.value.shown : null;
  const model = useMemo(() => (shown === null ? null : buildOntologyViewerModel(shown, i18n.language)), [shown, i18n.language]);

  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("ontologyViewer.loading")} loadingClassName="py-10" onRetry={reload} />;
  if (model === null) {
    return null;
  }
  const { whole } = state.value;
  if (whole.modules.length === 0) {
    return (
      <StatusMessage tone="info" title={t("ontologyViewer.empty.title")}>
        {t("ontologyViewer.empty.body")}
      </StatusMessage>
    );
  }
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
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      {/* The modules are where the page will group the DMW basis, pinned ontologies and the
          project's own (F77, a later package). */}
      <div className="flex flex-wrap items-end gap-x-6 gap-y-2">
        <TermSearch
          projectId={projectId}
          commit={commit}
          onPick={(term) => {
            select(term.iri, entityTypeOfKind(term.kind));
          }}
        />
        <ModuleList
          modules={whole.modules}
          chosenModuleId={chosenModule?.itemId ?? null}
          onChoose={(module) => {
            onSelectionChange({ ...selection, version: commit, module });
          }}
        />
      </div>
      <OntologyViewer
        model={model}
        rawPanel={<ModuleTurtle module={turtleModule} />}
        displayMode={selection.displayMode}
        entityType={pane}
        selectedEntityIri={selection.termIri}
        storageScope={`ontologyViewer:page:${commit}`}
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
