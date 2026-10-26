import { XMarkIcon } from "@heroicons/react/24/outline";
import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { readSegment } from "../../../api/content/sourcesApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import type { DocumentVersionRef } from "../../../shared/references/contentReferences";
import IconButton from "../../../ui/buttons/IconButton";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import Chip from "../../../ui/feedback/Chip";

interface SegmentFocusProps {
  document: DocumentVersionRef;
  segmentPath: string;
  onStartWorkflow?: () => void;
}

/** The segment a segment reference names, opened from the server by that reference (FR-CORPUS-4). */
export default function SegmentFocus({ document, segmentPath, onStartWorkflow }: SegmentFocusProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { documentId, version } = document;
  const load = useCallback(
    (signal: AbortSignal) => readSegment({ documentId, version }, segmentPath, signal),
    [documentId, version, segmentPath],
  );
  const { state: segment, reload } = useLoad(load);
  const title = t("sources.segment.title", { segmentPath });

  return (
    <section className="app-card mx-4 space-y-2 p-4 sm:mx-0" aria-label={title}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="app-title text-base font-semibold">{title}</h3>
          {segment.status === "loaded" ? (
            <>
              <Chip>{segment.value.segmentType}</Chip>
              <CopyReference value={segment.value.reference} />
            </>
          ) : null}
        </div>
        <IconButton
          onClick={() => void navigate(appPaths.sourceDocument({ documentId, version }), { replace: true })}
          label={t("sources.segment.close")}
          className="h-8 w-8 shrink-0"
        >
          <XMarkIcon className="h-4 w-4" />
        </IconButton>
      </div>
      {segment.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
      {segment.status === "failed" ? <ErrorNotice error={segment.error} onRetry={reload} compact={true} /> : null}
      {segment.status === "loaded" ? (
        <>
          {onStartWorkflow === undefined ? null : <AppButton variant="secondary" size="sm" onClick={onStartWorkflow}>{t("sources.segment.startWorkflow")}</AppButton>}
          <p className="app-text whitespace-pre-line text-sm">{segment.value.text}</p>
        </>
      ) : null}
    </section>
  );
}
