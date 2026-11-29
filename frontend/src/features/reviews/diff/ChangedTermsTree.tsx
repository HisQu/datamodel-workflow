import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { listOntologyTerms } from "../../../api/content/ontologyApi";
import type { Review, TripleChanges } from "../../../api/content/reviewDecoders";
import { useLoad } from "../../../shared/loading/useLoad";
import { parseNTriple, RDF_TYPE } from "../../../shared/rdf/nTriples";
import { appPaths } from "../../../shared/routing/appPaths";
import { useWorkspace } from "../../../shell/workspace";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { buildOntologyViewerModel, narrowedTree, OntologyHierarchyTree, ONTOLOGY_ENTITY_TYPES } from "../../ontology";
import TripleList from "../page/TripleList";

/** The IRI a statement is about; `null` for a blank node or a line that is no statement. */
function subjectIri(line: string): string | null {
  const triple = parseNTriple(line);
  return triple?.subject.kind === "iri" ? triple.subject.iri : null;
}

/** The terms the statements are about, each new where the change declares its type and removes no statement of it. */
function changedTerms(triples: TripleChanges): ReadonlyMap<string, "added" | "changed"> {
  const subjects = (lines: readonly string[]) => lines.map(parseNTriple).flatMap((triple) => (triple?.subject.kind === "iri" ? [{ iri: triple.subject.iri, typed: triple.predicate === RDF_TYPE }] : []));
  const removed = new Set(subjects(triples.removed).map((subject) => subject.iri));
  const terms = new Map<string, "added" | "changed">();
  for (const { iri, typed } of [...subjects(triples.added), ...subjects(triples.removed).map((subject) => ({ ...subject, typed: false }))]) {
    if (terms.get(iri) !== "added") terms.set(iri, typed && !removed.has(iri) ? "added" : "changed");
  }
  return terms;
}

/**
 * An ontology module's change in the Data model's own hierarchy at the reviewed head (#240; IM-DATA-MODEL's tree):
 * the terms it adds or changes, placed under their parents, each opening on the Data model at that head with its
 * statements. The removed statements, and added ones about no placed term, stay listed. Without a term to place, or
 * while the terms can't be read, every statement shows as before.
 */
export default function ChangedTermsTree({ review, triples, labels }: { review: Review; triples: TripleChanges; labels: Readonly<Record<string, string>> }) {
  const { t, i18n } = useTranslation();
  const { open } = useWorkspace();
  const projectId = review.changeSet.projectId;
  const head = review.head;
  const load = useCallback((signal: AbortSignal) => listOntologyTerms(projectId, head, null, signal), [projectId, head]);
  const { state, reload } = useLoad(load);
  const terms = useMemo(() => changedTerms(triples), [triples]);
  const trees = useMemo(() => {
    if (state.status !== "loaded") return [];
    const model = buildOntologyViewerModel(state.value, i18n.language);
    const iris = new Set(terms.keys());
    return ONTOLOGY_ENTITY_TYPES.map((type) => ({ type, entities: narrowedTree(model.entitiesByType[type], iris) })).filter((tree) => tree.entities.length > 0);
  }, [state, terms, i18n.language]);
  const added = <TripleList title={t("reviews.item.added", { count: triples.addedCount })} lines={triples.added} labels={labels} tone="added" />;
  const removed = <TripleList title={t("reviews.item.removed", { count: triples.removedCount })} lines={triples.removed} labels={labels} tone="removed" />;
  if (state.status === "loading") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  // The added statements the trees place are said there; the rest, such as those about no term at the head, stay listed.
  const placed = new Set(trees.flatMap((tree) => tree.entities.map((entity) => entity.iri)));
  const uncovered = triples.added.filter((line) => {
    const iri = subjectIri(line);
    return iri === null || !placed.has(iri);
  });
  if (trees.length === 0) {
    return (
      <>
        {state.status === "failed" ? <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact /> : null}
        {added}
        {removed}
      </>
    );
  }
  return (
    <>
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
              const change = terms.get(iri);
              return change === undefined ? null : <Chip className="shrink-0">{t(`reviews.curation.changes.${change}`)}</Chip>;
            }}
            onSelect={(iri) => {
              open(appPaths.ontology({ version: head, termIri: iri }));
            }}
            t={t}
          />
        </section>
      ))}
      {removed}
      <TripleList title={t("reviews.item.added", { count: uncovered.length + triples.addedCount - triples.added.length })} lines={uncovered} labels={labels} tone="added" />
    </>
  );
}
