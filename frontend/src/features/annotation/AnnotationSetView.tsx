import { useCallback, useMemo } from "react";
import { Trans, useTranslation } from "react-i18next";
import { Link } from "react-router";
import { readAuthoredItem } from "../../api/content/authoring/processAuthoringApi";
import type { AnnotationSet } from "../../api/threads/liveMessages";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import { parseContentAddress, parseDocumentVersionRef } from "../../shared/references/contentReferences";
import { appPaths } from "../../shared/routing/appPaths";
import CopyReference from "../../ui/content/CopyReference";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import ItemReferenceName from "../items/ItemReferenceName";
import DocumentVersionName from "../sources/document/DocumentVersionName";
import { segmentDisplayName } from "../sources/document/documentNames";
import { useSourceDocument } from "../sources/document/useSourceDocument";
import AnnotationTextEditor from "./AnnotationTextEditor";
import { groupByDocument, placeAnnotations, type IndexedAnnotation } from "./annotationPlacement";

interface LabelListNames {
  readonly listName: string;
  /** The readable name of each label key. */
  readonly labels: ReadonlyMap<string, string>;
}

const NO_LABEL_NAMES: ReadonlyMap<string, string> = new Map();

/**
 * An annotation set (W-6) on the text it annotates: each segment of the exact document
 * version, its spans in label colours with the label names, as v1's span view showed them.
 * Each document version loads, fails and retries on its own, through the session's
 * document cache; label names come separately, and labels show by key until they do.
 *
 * Read-only for now. Editing in a review (it needs the edited answer to update the merged
 * proposal) turns on the editor's `editable` in `AnnotatedDocument`: each span's `id` is
 * its index in the set, and `documentOffsetsOf` turns a selected span back into the
 * server's offsets.
 */
export default function AnnotationSetView({ output }: { output: AnnotationSet }) {
  const { t } = useTranslation();
  const groups = useMemo(() => groupByDocument(output), [output]);
  const labelList = output.label_list;
  const loadLabels = useCallback(async (signal: AbortSignal): Promise<LabelListNames | null> => {
    // Without the label list (no access, or gone), labels show by their keys and the list by its ID.
    const item = await readAuthoredItem(labelList, signal).catch(() => null);
    if (item === null) {
      return null;
    }
    const labels = item.content?.kind === "label_list" ? item.content.definition.labels : [];
    return { listName: item.name, labels: new Map(labels.map((label) => [label.key, label.name])) };
  }, [labelList]);
  const { state: labels } = useLoad(loadLabels);
  const names = labels.status === "loaded" ? labels.value : null;

  return (
    <section className="space-y-2 text-sm">
      <p>
        <Trans
          i18nKey="threads.output.annotations"
          count={output.annotations.length}
          components={{
            document: <DocumentVersionName reference={output.document} />,
            labels: <ItemReferenceName reference={output.label_list} knownName={names?.listName ?? null} />,
          }}
        />
      </p>
      <details className="text-xs">
        <summary className="app-text-muted cursor-pointer">{t("threads.output.annotationDetails")}</summary>
        <dl className="mt-1 space-y-1">
          {[...groups.keys()].map((reference) => <ReferenceRow key={reference} term={t("threads.output.annotationDocument")} reference={reference} />)}
          <ReferenceRow term={t("threads.output.annotationLabelList")} reference={output.label_list} />
        </dl>
      </details>
      {[...groups]
        // The set's document is named in the heading; its text shows only if annotations lie in it.
        .filter(([, annotations]) => annotations.length > 0 || groups.size === 1)
        .map(([reference, annotations]) => (
          <AnnotatedDocument
            key={reference}
            reference={reference}
            annotations={annotations}
            labelNames={names?.labels ?? NO_LABEL_NAMES}
            named={reference !== output.document}
          />
        ))}
    </section>
  );
}

function ReferenceRow({ term, reference }: { term: string; reference: string }) {
  return (
    <div className="flex flex-wrap items-center gap-x-2">
      <dt className="app-text-muted">{term}</dt>
      <dd className="flex min-w-0 items-center gap-1 break-all font-mono text-[11px]">
        {reference}
        <CopyReference value={reference} />
      </dd>
    </div>
  );
}

interface AnnotatedDocumentProps {
  reference: string;
  annotations: readonly IndexedAnnotation[];
  labelNames: ReadonlyMap<string, string>;
  /** Whether to name the document: when it is not the one the heading names (W-15). */
  named: boolean;
}

function AnnotatedDocument({ reference, annotations, labelNames, named }: AnnotatedDocumentProps) {
  const { t } = useTranslation();
  const version = parseDocumentVersionRef(reference);
  const { state, reload } = useSourceDocument(version);
  const document = state.status === "loaded" ? state.value : null;
  const placement = useMemo(() => (document === null ? null : placeAnnotations(document, annotations)), [document, annotations]);
  return (
    <div className="space-y-3">
      {named ? <h4 className="text-xs font-semibold"><DocumentVersionName reference={reference} /></h4> : null}
      {state.status === "loading" ? <LoadingIndicator label={t("threads.output.annotationsLoading")} className="justify-start" /> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} compact /> : null}
      {placement?.segments.map((segment) => {
        const name = segment.segmentPath === "" ? null : segmentDisplayName(segment.segmentPath);
        return (
          <div key={segment.segmentPath}>
            {name === null || version === null ? null : (
              <h4 className="mb-1 text-xs font-semibold">
                <Link to={appPaths.sourceDocument(version, segment.segmentPath)} title={`${reference}#${segment.segmentPath}`} className="app-link">{name}</Link>
              </h4>
            )}
            <AnnotationTextEditor
              text={segment.text}
              entities={segment.annotations}
              labelNames={labelNames}
              selectLabel={t("threads.output.annotationLabel")}
              addLabel={t("threads.output.annotationAdd")}
              deleteLabel={t("threads.output.annotationDelete")}
              annotationListLabel={name === null ? t("threads.output.annotationsInText") : t("threads.output.annotationsInSegment", { segment: name })}
            />
          </div>
        );
      })}
      {/* Without a text to show them in (still loading, unreadable, or no exact version), its annotations are listed. */}
      {state.status === "loading" ? null : <UnplacedAnnotations annotations={placement?.unplaced ?? annotations} labelNames={labelNames} />}
    </div>
  );
}

/** Annotations the text can't show: their label, quote and segment, as v1 listed them. */
function UnplacedAnnotations({ annotations, labelNames }: { annotations: readonly IndexedAnnotation[]; labelNames: ReadonlyMap<string, string> }) {
  const { t } = useTranslation();
  if (annotations.length === 0) {
    return null;
  }
  return (
    <div className="text-xs">
      <p className="app-text-muted">{t("threads.output.annotationsUnplaced")}</p>
      <ul className="space-y-0.5">
        {annotations.map(({ index, annotation }) => {
          const segmentPath = parseContentAddress(annotation.segment)?.segmentPath ?? null;
          return (
            <li key={index}>
              {labelNames.get(annotation.label) ?? annotation.label}: <q>{annotation.quote}</q>
              {segmentPath === null ? null : <span className="app-text-muted" title={annotation.segment}> ({segmentDisplayName(segmentPath)})</span>}
              {annotation.note === "" ? null : <span className="app-text-muted"> {annotation.note}</span>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
