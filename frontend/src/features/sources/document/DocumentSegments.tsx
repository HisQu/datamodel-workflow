import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readDocumentAnnotations, type AnnotatedSpan } from "../../../api/annotationsApi";
import type { DocumentSegment, DocumentVersionRef } from "../../../api/sourcesApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import AnnotationTextEditor, { type EditableAnnotationEntity } from "../../annotation/AnnotationTextEditor";
import { hasValidAnnotationSpan, type SpannedAnnotationEntity } from "../../annotation/annotationSpans";

interface DocumentSegmentsProps {
  document: DocumentVersionRef;
  segments: readonly DocumentSegment[];
}

const NO_SPANS: readonly AnnotatedSpan[] = [];

/**
 * The document's segments, each with its annotations drawn inline. Annotations load on
 * their own: when they fail or are not available yet, the segment text still shows.
 */
export default function DocumentSegments({ document, segments }: DocumentSegmentsProps) {
  const { t } = useTranslation();
  const loadAnnotations = useCallback(
    (signal: AbortSignal) => readDocumentAnnotations(document, signal),
    [document],
  );
  const { state: annotations, reload } = useLoad(loadAnnotations);

  return (
    <section>
      <div className="px-4 sm:px-0">
        <h3 className="app-title text-base font-semibold">{t("sources.document.segments")}</h3>
      </div>
      <div className="mt-4">
        {annotations.status === "loading" ? <LoadingIndicator label={t("sources.document.loadingAnnotations")} /> : null}
        {annotations.status === "failed" ? <ErrorNotice error={annotations.error} onRetry={reload} compact={true} /> : null}
      </div>
      <div className="app-divider-top mt-2">
        <dl className="app-divide-y">
          {segments.map((segment) => (
            <AnnotatedSegment
              key={segment.segmentPath}
              segment={segment}
              spans={
                annotations.status === "loaded"
                  ? (annotations.value.spansBySegmentPath[segment.segmentPath] ?? NO_SPANS)
                  : NO_SPANS
              }
            />
          ))}
        </dl>
      </div>
    </section>
  );
}

function AnnotatedSegment({ segment, spans }: { segment: DocumentSegment; spans: readonly AnnotatedSpan[] }) {
  const { t } = useTranslation();
  const entities: Array<SpannedAnnotationEntity<EditableAnnotationEntity>> = spans
    .map((span, index) => ({ ...span, id: `${segment.segmentPath}-${index}` }))
    .filter((entity): entity is SpannedAnnotationEntity<EditableAnnotationEntity> =>
      hasValidAnnotationSpan(segment.text, entity),
    );

  return (
    <DefinitionListItem
      term={t("sources.document.segment", { segmentPath: segment.segmentPath })}
      className="px-4 py-6 sm:px-0"
      termClassName="app-title"
      valueClassName="app-detail-value-muted"
    >
      <div id={`segment-${segment.segmentPath}`}>
        {entities.length > 0 ? (
          <AnnotationTextEditor
            text={segment.text}
            entities={entities}
            emptyText=""
            selectLabel=""
            addLabel=""
            deleteLabel=""
          />
        ) : (
          <span className="whitespace-pre-line">{segment.text}</span>
        )}
      </div>
    </DefinitionListItem>
  );
}
