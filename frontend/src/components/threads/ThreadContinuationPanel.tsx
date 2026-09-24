import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ContinuationPreview, Thread } from "../../threads/types";
import AppButton from "../ui/AppButton";

interface Props {
  thread: Thread;
  busy: boolean;
  onPreview: () => Promise<ContinuationPreview>;
  onCompact: () => Promise<void>;
  onContinueNew: () => Promise<void>;
}

export default function ThreadContinuationPanel({ thread, busy, onPreview, onCompact, onContinueNew }: Props) {
  const { t } = useTranslation();
  const [preview, setPreview] = useState<ContinuationPreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const context = useRef("");
  context.current = `${thread._id}:${thread.revision}`;
  useEffect(() => { setPreview(null); setError(null); setLoading(false); }, [thread._id, thread.revision]);
  const load = async () => {
    const requestedContext = context.current;
    setLoading(true); setError(null);
    try {
      const result = await onPreview();
      if (requestedContext === context.current) setPreview(result);
    } catch (cause) {
      if (requestedContext === context.current)
        setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
    } finally { if (requestedContext === context.current) setLoading(false); }
  };
  return <details className="threads-model-detail threads-continuation" aria-label={t("threads.continuationTitle")}>
    <summary>{t("threads.continuationTitle")}</summary>
    <p className="threads-hint">{t("threads.continuationHelp")}</p>
    <AppButton size="sm" onClick={() => void load()} disabled={loading || busy}>{t("threads.previewContext")}</AppButton>
    {error && <p role="alert" className="threads-error">{error}</p>}
    {preview && <div className="threads-continuation-preview">
      <h4>{t("threads.originalIntent")}</h4><p>{preview.original_intent.text}</p>
      {preview.active_corrections.length > 0 && <><h4>{t("threads.activeCorrections")}</h4>
        <ul>{preview.active_corrections.map(item => <li key={`${item.thread_id}:${item.item_id}`}>{item.text}</li>)}</ul></>}
      {preview.pending_notes.length > 0 && <p className="threads-hint">{t("threads.pendingNotes", { count: preview.pending_notes.length })}</p>}
      {preview.current_draft && <p>{t("threads.carriedDraft", { revision: preview.current_draft.revision,
        status: preview.current_draft.review || t("threads.unreviewed") })}</p>}
      {preview.questions.length > 0 && <p>{t("threads.carriedQuestions", { count: preview.questions.length })}</p>}
      {preview.source_refs.length > 0 && <p>{t("threads.carriedSources", { count: preview.source_refs.length })}</p>}
      {preview.unresolved.length > 0 && <p>{t("threads.carriedUnresolved", { count: preview.unresolved.length })}</p>}
    </div>}
    <div className="threads-actions">
      <AppButton size="sm" onClick={onCompact} disabled={busy || !preview}>{t("threads.compactContext")}</AppButton>
      {thread.task === "datamodel" && <AppButton size="sm" onClick={onContinueNew}
        disabled={busy || !preview}>{t("threads.continueInNewThread")}</AppButton>}
    </div>
  </details>;
}
