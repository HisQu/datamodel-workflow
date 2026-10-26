import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { DocumentSegment } from "../../../api/content/sourcesApi";
import { appPaths } from "../../../shared/routing/appPaths";
import type { DocumentVersionRef } from "../../../shared/references/contentReferences";
import { classNames } from "../../../ui/styles/classNames";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import { pageMapOf, SOURCE_URL_METADATA_KEY } from "./pageMap";
import SegmentPages from "./SegmentPages";
import EmptyState from "../../../ui/feedback/EmptyState";

interface DocumentSegmentsProps {
  document: DocumentVersionRef;
  segments: readonly DocumentSegment[];
  /** The segment the address names; it is marked in the list. */
  focusedSegmentPath: string | null;
  /** The document's metadata, for its page map and source PDF (ingestion.md IN-6). */
  metadata: Readonly<Record<string, string>>;
}

/**
 * The document's segments, each linkable. Annotations of a document are outputs of
 * annotation steps (FR-MODEL-7) and show in the Threads that made them.
 */
export default function DocumentSegments({ document, segments, focusedSegmentPath, metadata }: DocumentSegmentsProps) {
  const { t } = useTranslation();
  const pages = useMemo(() => pageMapOf(metadata), [metadata]);
  return (
    <section>
      <div className="px-4 sm:px-0">
        <h3 className="app-title text-base font-semibold">{t("sources.document.segments")}</h3>
      </div>
      <div className="app-divider-top mt-4">
        {segments.length === 0 ? <EmptyState className="px-4 py-6 sm:px-0">{t("sources.document.noSegments")}</EmptyState> : null}
        <dl className="app-divide-y">
          {segments.map((segment) => (
            <DefinitionListItem
              key={segment.segmentPath}
              term={
                <>
                <Link
                  to={appPaths.sourceDocument(document, segment.segmentPath)}
                  className="app-link"
                  aria-current={segment.segmentPath === focusedSegmentPath ? "location" : undefined}
                >
                  {t("sources.document.segment", { segmentPath: segment.segmentPath })}
                </Link>
                <span className="block">
                  {segment.segmentPath.split("/").slice(0, -1).map((part, index, parts) => {
                    const path = parts.slice(0, index + 1).join("/");
                    return <Link key={path} to={appPaths.sourceDocument(document, path)} className="app-link mr-2 text-xs">{part}</Link>;
                  })}
                  <SegmentPages pages={pages} sourceUrl={metadata[SOURCE_URL_METADATA_KEY]} start={segment.start} end={segment.end} />
                </span>
                </>
              }
              className={classNames("px-4 py-6 sm:px-2", segment.segmentPath === focusedSegmentPath && "app-card-muted")}
              termClassName="app-title"
              valueClassName="app-detail-value-muted"
            >
              <div id={`segment-${segment.segmentPath}`}>
                <span className="whitespace-pre-line">{segment.text}</span>
              </div>
            </DefinitionListItem>
          ))}
        </dl>
      </div>
    </section>
  );
}
