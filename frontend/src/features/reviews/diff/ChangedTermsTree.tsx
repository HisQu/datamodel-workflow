import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { listOntologyTerms } from "../../../api/content/ontologyApi";
import type { Review, TripleChanges } from "../../../api/content/reviewDecoders";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { useWorkspace } from "../../../shell/workspace";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import { buildOntologyViewerModel, narrowedTree, OntologyHierarchyTree, ONTOLOGY_ENTITY_TYPES } from "../../ontology";
import { labelIn } from "../conflicts/conflictTermNames";
import TripleList from "../page/TripleList";
import { moduleTermChanges, TERM_STATUSES } from "./moduleTermChanges";

/**
 * An ontology module's change by term (#240, #250; IM-THREAD "a small one shows the obvious first"): first how many
 * terms it adds, changes and removes, as the server judged them; then the added and changed terms in the Data model's
 * own hierarchy at the reviewed head, each opening there; the removed ones, and any the tree can't place, by name. The
 * statements themselves stay reachable in the fold below, open by themselves when no term changed.
 */
export default function ChangedTermsTree({
  review,
  triples,
  labels,
}: {
  review: Review;
  triples: TripleChanges;
  labels: Readonly<Record<string, string>>;
}) {
  const { t, i18n } = useTranslation();
  const { open } = useWorkspace();
  const projectId = review.changeSet.projectId;
  const head = review.head;
  const load = useCallback(
    (signal: AbortSignal) => listOntologyTerms(projectId, head, null, signal),
    [projectId, head],
  );
  const { state, reload } = useLoad(load);
  const { statuses, counts } = useMemo(() => moduleTermChanges(triples.termChanges), [triples.termChanges]);
  const [statementsShown, setStatementsShown] = useState(statuses.size === 0);
  const trees = useMemo(() => {
    if (state.status !== "loaded") return [];
    const model = buildOntologyViewerModel(state.value, i18n.language);
    const iris = new Set([...statuses].flatMap(([iri, status]) => (status === "removed" ? [] : [iri])));
    return ONTOLOGY_ENTITY_TYPES.map((type) => ({
      type,
      entities: narrowedTree(model.entitiesByType[type], iris),
    })).filter((tree) => tree.entities.length > 0);
  }, [state, statuses, i18n.language]);
  // The head's tree can't show a removed term, nor one it doesn't declare or couldn't load: those go by name.
  const placed = new Set(trees.flatMap(({ entities }) => entities.map((entity) => entity.iri)));
  const settled = state.status === "loaded" || state.status === "failed";
  const outside = triples.termChanges.filter(
    (term) => statuses.get(term.iri) === "removed" || (settled && !placed.has(term.iri)),
  );
  const statementCount = triples.addedCount + triples.removedCount;
  const summary = TERM_STATUSES.filter((status) => counts[status] > 0).map((status) =>
    t(`reviews.item.terms.${status}`, { count: counts[status] }),
  );
  return (
    <div className="space-y-3">
      {summary.length > 0 ? <p className="text-sm">{summary.join(" · ")}</p> : null}
      {state.status === "loading" || state.status === "failed" ? (
        <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />
      ) : null}
      {trees.map(({ type, entities }) => (
        <section key={type} className="space-y-1">
          <h4 className="app-subsection-title text-sm">{t(`ontologyViewer.entityTypes.${type}`)}</h4>
          <OntologyHierarchyTree
            entities={entities}
            entityType={type}
            selectedIri={null}
            storageKey={null}
            failingIris={null}
            trailing={(iri) => {
              const status = statuses.get(iri);
              return status === undefined ? null : (
                <Chip className="shrink-0">{t(`reviews.curation.changes.${status}`)}</Chip>
              );
            }}
            onSelect={(iri) => {
              open(appPaths.ontology({ version: head, termIri: iri }));
            }}
            t={t}
          />
        </section>
      ))}
      {outside.length > 0 ? (
        <ul className="flex flex-wrap gap-x-3 gap-y-1 text-sm">
          {outside.map((term) => (
            <li key={term.iri} className="flex min-w-0 items-center gap-1 [overflow-wrap:anywhere]">
              {labelIn(term.labels, i18n.language) ?? labels[term.iri] ?? t("reviews.unnamedTerm")}
              <Chip className="shrink-0">{t(`reviews.curation.changes.${statuses.get(term.iri) ?? "changed"}`)}</Chip>
            </li>
          ))}
        </ul>
      ) : null}
      {statementCount > 0 ? (
        <ExpandableSection
          title={t("reviews.item.statements", { count: statementCount })}
          expanded={statementsShown}
          onToggle={() => {
            setStatementsShown((shown) => !shown);
          }}
          bodyClassName="space-y-3"
          persistAfterFirstExpand
        >
          <TripleList
            title={t("reviews.item.added", { count: triples.addedCount })}
            lines={triples.added}
            labels={labels}
            tone="added"
          />
          <TripleList
            title={t("reviews.item.removed", { count: triples.removedCount })}
            lines={triples.removed}
            labels={labels}
            tone="removed"
          />
        </ExpandableSection>
      ) : null}
    </div>
  );
}
