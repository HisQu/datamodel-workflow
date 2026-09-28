import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { CorpusRecord } from "../../api/corpusImports";
import { sourceRevisionApi, SourceRevisionSummary } from "../../api/sourceRevisions";
import { briefDocumentRevision, DocumentRef, sameDocumentRef } from "../../types/documentRef";
import AppButton from "../ui/AppButton";

interface Props {
  record: CorpusRecord;
  onSelect: (document: DocumentRef) => void;
  onCancel: () => void;
}

/** Selects one server-verified, published source revision; no candidate or latest-revision substitution. */
export default function SourceRevisionPicker({ record, onSelect, onCancel }: Props) {
  const { t } = useTranslation();
  const { fetchJSON } = useAuth();
  const api = useMemo(() => sourceRevisionApi(fetchJSON, record.document_id), [fetchJSON, record.document_id]);
  const [history, setHistory] = useState<SourceRevisionSummary[]>([]);
  const [nextBefore, setNextBefore] = useState<string | null>(null);
  const [historyBusy, setHistoryBusy] = useState(false);
  const [choosing, setChoosing] = useState(false);
  const [error, setError] = useState("");
  const generation = useRef(0);
  const tRef = useRef(t);
  tRef.current = t;
  const identity = JSON.stringify(record.current);

  useEffect(() => {
    const current = ++generation.current;
    setHistory([]); setNextBefore(null); setError(""); setHistoryBusy(true); setChoosing(false);
    void api.history().then(page => {
      if (generation.current !== current) return;
      setHistory(page.items); setNextBefore(page.next_before);
    }).catch(cause => {
      if (generation.current === current)
        setError(cause instanceof Error ? cause.message : tRef.current("sourceRevisions.loadFailed"));
    }).finally(() => { if (generation.current === current) setHistoryBusy(false); });
    return () => { generation.current = current + 1; };
  }, [api, identity]);

  const choose = async (expected: DocumentRef) => {
    if (choosing) return;
    const current = generation.current;
    setChoosing(true); setError("");
    try {
      const view = await api.revision(expected.revision);
      if (generation.current !== current) return;
      if (!sameDocumentRef(view.revision.document, expected)) {
        setError(t("sourcePicker.referenceMismatch"));
        return;
      }
      if (!view.activated) {
        setError(t("sourcePicker.notPublished"));
        return;
      }
      onSelect(view.revision.document);
    } catch (cause) {
      if (generation.current === current)
        setError(cause instanceof Error ? cause.message : t("sourceRevisions.loadFailed"));
    } finally { if (generation.current === current) setChoosing(false); }
  };
  const loadMore = async () => {
    if (!nextBefore || historyBusy) return;
    const current = generation.current;
    setHistoryBusy(true); setError("");
    try {
      const page = await api.history(nextBefore);
      if (generation.current !== current) return;
      setHistory(previous => {
        const seen = new Set(previous.map(item => item.document.revision));
        return [...previous, ...page.items.filter(item => {
          if (seen.has(item.document.revision)) return false;
          seen.add(item.document.revision);
          return true;
        })];
      });
      setNextBefore(page.next_before);
    } catch (cause) {
      if (generation.current === current)
        setError(cause instanceof Error ? cause.message : t("sourceRevisions.loadFailed"));
    } finally { if (generation.current === current) setHistoryBusy(false); }
  };
  const older = history.filter(item => item.document.project_id === record.current.project_id &&
    item.document.corpus_id === record.current.corpus_id && item.document.document_id === record.document_id &&
    !sameDocumentRef(item.document, record.current));

  return <section className="app-card space-y-2 p-3" aria-label={record.document_id}>
    <div className="flex flex-wrap items-center gap-2">
      <strong className="break-all" title={record.document_id}>{record.document_id}</strong>
      <span className="app-help-text" title={record.current.revision}>{briefDocumentRevision(record.current.revision)}</span>
      <AppButton size="sm" disabled={choosing} onClick={() => void choose(record.current)}>
        {t("sourcePicker.selectCurrent")}</AppButton>
      <AppButton size="sm" disabled={choosing} onClick={onCancel}>{t("sourcePicker.cancel")}</AppButton>
    </div>
    <details><summary>{t("sourceRevisions.revisionDetails")}</summary>
      <code className="break-all">{record.current.revision}</code>
      <code className="block break-all">{record.current.text_sha256}</code>
    </details>
    <details><summary>{t("sourcePicker.olderRevisions")}</summary>
      {older.length ? <ul className="space-y-1">
        {older.map(item => <li key={item.document.revision} className="flex flex-wrap items-center gap-2">
          <span title={item.document.revision}>{record.document_id} · {briefDocumentRevision(item.document.revision)}</span>
          <span className="app-help-text">{item.reason}</span>
          <AppButton size="sm" disabled={choosing} onClick={() => void choose(item.document)}>
            {t("sourcePicker.selectRevision")}</AppButton>
          <details><summary>{t("sourceRevisions.revisionDetails")}</summary>
            <code className="break-all">{item.document.revision}</code>
            <code className="block break-all">{item.document.text_sha256}</code>
          </details>
        </li>)}
      </ul> : !historyBusy && <p className="app-help-text">{t("sourcePicker.noOlderRevisions")}</p>}
      {nextBefore && <AppButton size="sm" disabled={historyBusy || choosing} onClick={() => void loadMore()}>
        {t("sourceRevisions.loadOlder")}</AppButton>}
    </details>
    {historyBusy && <p role="status" className="app-help-text">{t("sourceRevisions.loading")}</p>}
    {error && <p role="alert" className="app-error-text">{error}</p>}
  </section>;
}
