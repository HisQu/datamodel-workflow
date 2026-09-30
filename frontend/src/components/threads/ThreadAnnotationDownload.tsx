import { useTranslation } from "react-i18next";
import type { Thread, ThreadItem } from "../../threads/types";
import { formatAnnotationDownload } from "../../utils/annotationDownload";
import { downloadFile, formatDownloadFilename } from "../../utils/download";
import DownloadMenu from "../ui/DownloadMenu";

interface Props {
  thread: Thread;
  draftItem: ThreadItem;
  attemptItem: ThreadItem | undefined;
  disabled?: boolean;
}

export function threadAnnotationDownloadPayload(
  thread: Thread, draftItem: ThreadItem, attemptItem: ThreadItem | undefined,
) {
  if (draftItem.type !== "draft") return null;
  const content = draftItem.body.content;
  const revision = draftItem.body.revision;
  const prepared = attemptItem?.type === "attempt" ? attemptItem.body.prepared : undefined;
  if (thread.task !== "annotation" || draftItem.type !== "draft" ||
      !thread.current_draft || thread.current_draft.item_id !== draftItem.item_id ||
      thread.current_draft.revision !== revision || typeof revision !== "number" ||
      !content || "kind" in content || !content.draft ||
      attemptItem?.type !== "attempt" || draftItem.body.attempt_id !== attemptItem.item_id ||
      !prepared?.document || !prepared.header || !Array.isArray(prepared.subentries) ||
      !prepared.snapshot || content.draft.subentries.length !== prepared.subentries.length) return null;

  return {
    task: "annotation" as const,
    thread_id: thread._id,
    branch: thread.branch,
    draft_item_id: draftItem.item_id,
    draft_revision: revision,
    attempt_id: attemptItem.item_id,
    source_document: prepared.document,
    snapshot: prepared.snapshot,
    header_text: prepared.header.text,
    subentry_texts: prepared.subentries.map(section => section.text),
    annotation: content.draft,
    report: content.report,
  };
}

export default function ThreadAnnotationDownload({ thread, draftItem, attemptItem, disabled = false }: Props) {
  const { t } = useTranslation();
  const payload = threadAnnotationDownloadPayload(thread, draftItem, attemptItem);
  if (!payload) return null;
  const baseName = `annotation_draft_${payload.source_document.document_id}_${thread._id}_${draftItem.item_id}_r${payload.draft_revision}`;
  return <DownloadMenu label={t("threads.downloadSavedDraft", { defaultValue: "Download saved draft" })}
    disabled={disabled} defaultFilename={baseName}
    onSelectFormat={format => downloadFile({
      filename: formatDownloadFilename(baseName, format), format,
      content: formatAnnotationDownload(payload, {
        title: t("annotationReview.export.title"),
        sourceLine: `${t("threads.sourceDocument", { defaultValue: "Source document" })}: ${payload.source_document.document_id}`,
        metadataLines: [
          `${t("threads.exportDraftIdentity", { defaultValue: "Thread draft" })}: ${payload.thread_id}/${payload.draft_item_id}#${payload.draft_revision}`,
          `${t("threads.exportSourceRevision", { defaultValue: "Source revision" })}: ${payload.source_document.revision}`,
          `${t("threads.exportSnapshot", { defaultValue: "Snapshot" })}: ${payload.snapshot.closure_sha256}`,
        ],
        headerTitle: t("annotationReview.export.headerEntities"),
        subentryTitle: t("annotationReview.export.subentryEntities"),
        noHeaderEntities: t("annotationReview.export.noHeaderEntities"),
        noSubentryEntities: t("annotationReview.export.noSubentryEntities"),
        spanLabel: t("annotationReview.export.span"),
        headerEntities: payload.annotation.header,
        subentryEntities: payload.annotation.subentries.flat(),
      }, format),
    })} />;
}
