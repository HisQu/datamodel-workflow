import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { SourceConflictDetail, SourcePreview, SourceRevisionSummary, SourceView, sourceRevisionApi } from "../../api/sourceRevisions";
import { briefDocumentRevision, sameDocumentRef } from "../../types/documentRef";
import { ApiError } from "../../utils/apiError";
import AppButton from "../ui/AppButton";
import StatusMessage from "../ui/StatusMessage";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import { AmbiguousLineEndingsError, applyTextareaEdit, textareaProjection } from "./textareaEdit";
import SourceDerivativePanel from "./SourceDerivativePanel";
import "./sourceRevision.css";

type PendingSave = { identity: string; operationId: string };

function conflictDetail(error: unknown): SourceConflictDetail | null {
  if (!(error instanceof ApiError) || error.status !== 409) return null;
  try {
    const body = JSON.parse(error.body);
    const detail = body.detail ?? body;
    return detail && typeof detail === "object" ? detail as SourceConflictDetail : null;
  } catch { return null; }
}

function displayDate(value: string, locale: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString(locale);
}

interface Props {
  documentId: string;
  onRevisionState?: (changed: boolean) => void;
  onRevisionSaved?: (reference: SourceView["revision"]["document"]) => void;
  initiallyOpen?: boolean;
  showDerivatives?: boolean;
}

export default function SourceRevisionPanel({ documentId, onRevisionState, onRevisionSaved, initiallyOpen = false,
  showDerivatives = false }: Props) {
  const { t, i18n } = useTranslation();
  const locale = i18n?.language?.startsWith("de") ? "de-DE" : "en-US";
  const { fetchJSON } = useAuth();
  const api = useMemo(() => sourceRevisionApi(fetchJSON, documentId), [fetchJSON, documentId]);
  const [currentView, setCurrentView] = useState<SourceView | null>(null);
  const [shownView, setShownView] = useState<SourceView | null>(null);
  const [history, setHistory] = useState<SourceRevisionSummary[]>([]);
  const [nextBefore, setNextBefore] = useState<string | null>(null);
  const [historyBusy, setHistoryBusy] = useState(false);
  const [sections, setSections] = useState<string[]>([]);
  const [reason, setReason] = useState("");
  const [preview, setPreview] = useState<{ identity: string; result: SourcePreview } | null>(null);
  const [conflict, setConflict] = useState<SourceConflictDetail | null>(null);
  const [comparisonView, setComparisonView] = useState<SourceView | null>(null);
  const [comparisonError, setComparisonError] = useState("");
  const [comparisonRetry, setComparisonRetry] = useState(0);
  const [latestView, setLatestView] = useState<SourceView | null>(null);
  const [latestError, setLatestError] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [currentBusy, setCurrentBusy] = useState(false);
  const [open, setOpen] = useState(initiallyOpen);
  const pendingSave = useRef<PendingSave | null>(null);
  const scope = useRef({ documentId, generation: 0 });
  if (scope.current.documentId !== documentId)
    scope.current = { documentId, generation: scope.current.generation + 1 };
  const active = (generation: number) => scope.current.documentId === documentId && scope.current.generation === generation;
  const loadSerial = useRef(0);
  const selectionSerial = useRef(0);
  const historySerial = useRef(0);
  const operationSerial = useRef(0);
  const onRevisionStateRef = useRef(onRevisionState);
  onRevisionStateRef.current = onRevisionState;
  const tRef = useRef(t);
  tRef.current = t;
  const identityRef = useRef("");

  const loadCurrent = useCallback(async (resetEditor: boolean) => {
    const serial = ++loadSerial.current;
    const generation = scope.current.generation;
    setCurrentBusy(true);
    try {
      const view = await api.current();
      if (serial !== loadSerial.current || scope.current.generation !== generation || scope.current.documentId !== documentId) return null;
      setCurrentView(view);
      onRevisionStateRef.current?.(!sameDocumentRef(view.current, view.original));
      if (resetEditor) {
        ++selectionSerial.current;
        setShownView(view);
        ++operationSerial.current;
        setSections(view.revision.sections);
        setReason(""); setPreview(null); setConflict(null); setError("");
        pendingSave.current = null;
      }
      return view;
    } catch (cause) {
      if (serial === loadSerial.current && scope.current.generation === generation && scope.current.documentId === documentId)
        setError(cause instanceof Error ? cause.message : tRef.current("sourceRevisions.loadFailed"));
      return null;
    } finally {
      if (serial === loadSerial.current && scope.current.generation === generation && scope.current.documentId === documentId)
        setCurrentBusy(false);
    }
  }, [api, documentId]);

  useEffect(() => {
    const loads = loadSerial;
    const selections = selectionSerial;
    const histories = historySerial;
    const operations = operationSerial;
    const scoped = scope;
    setCurrentView(null); setShownView(null); setHistory([]); setNextBefore(null); setHistoryBusy(false); setSections([]);
    setComparisonView(null); setComparisonError(""); setLatestView(null); setLatestError(""); setPreview(null); setConflict(null);
    setReason(""); setError(""); setNotice(""); setBusy(false); setCurrentBusy(false);
    pendingSave.current = null;
    void loadCurrent(true);
    return () => { ++loads.current; ++selections.current; ++histories.current; ++operations.current; ++scoped.current.generation; };
  }, [loadCurrent]);

  const selectedIsCurrent = Boolean(currentView && shownView && sameDocumentRef(shownView.revision.document, currentView.current));
  const editable = Boolean(selectedIsCurrent && shownView?.can_edit && shownView?.activated);
  const originalSections = shownView?.revision.sections ?? [];
  const actualSections = sections;
  const identity = JSON.stringify([shownView?.revision.document.revision, actualSections, reason]);
  identityRef.current = identity;
  const changed = actualSections.some((section, index) => section !== originalSections[index]);
  const exactPreview = preview?.identity === identity && currentView &&
    preview.result.current && sameDocumentRef(preview.result.current, currentView.current) ? preview.result : null;

  const invalidate = () => { ++operationSerial.current; setPreview(null); setConflict(null); setLatestView(null); setNotice(""); setError(""); pendingSave.current = null; };
  const showRevision = async (id: string) => {
    if (!currentView) return;
    const generation = scope.current.generation;
    if (id === currentView.current.revision) {
      ++selectionSerial.current;
      setShownView(currentView);
      setSections(currentView.revision.sections);
      setReason(""); invalidate();
      return;
    }
    const serial = ++selectionSerial.current;
    setBusy(true); setError("");
    try {
      const view = await api.revision(id);
      if (!active(generation) || serial !== selectionSerial.current) return;
      setShownView(view); setSections(view.revision.sections);
      setReason(""); invalidate();
    } catch (cause) {
      if (active(generation) && serial === selectionSerial.current) setError(cause instanceof Error ? cause.message : t("sourceRevisions.loadFailed"));
    } finally { if (active(generation) && serial === selectionSerial.current) setBusy(false); }
  };
  const loadHistory = async (reset: boolean) => {
    if (!reset && (!nextBefore || historyBusy)) return;
    const generation = scope.current.generation;
    const serial = ++historySerial.current;
    setHistoryBusy(true);
    try {
      const result = await api.history(reset ? undefined : nextBefore!);
      if (!active(generation) || serial !== historySerial.current) return;
      setHistory(previous => {
        if (reset) return result.items;
        const seen = new Set(previous.map(item => item.document.revision));
        return [...previous, ...result.items.filter(item => {
          const revision = item.document.revision;
          if (seen.has(revision)) return false;
          seen.add(revision);
          return true;
        })];
      });
      setNextBefore(result.next_before);
    } catch (cause) {
      if (active(generation) && serial === historySerial.current)
        setError(cause instanceof Error ? cause.message : t("sourceRevisions.loadFailed"));
    } finally {
      if (active(generation) && serial === historySerial.current) setHistoryBusy(false);
    }
  };
  const openPanel = () => {
    setOpen(true);
    void loadHistory(true);
  };
  useEffect(() => {
    if (!open || !currentView || sameDocumentRef(currentView.current, currentView.original)) return;
    const original = currentView.original.revision;
    const generation = scope.current.generation;
    let active = true;
    setComparisonError("");
    void api.revision(original).then(view => {
      if (active && scope.current.generation === generation && scope.current.documentId === documentId) setComparisonView(view);
    }).catch(cause => {
      if (active && scope.current.generation === generation && scope.current.documentId === documentId)
        setComparisonError(cause instanceof Error ? cause.message : tRef.current("sourceRevisions.loadFailed"));
    });
    return () => { active = false; };
  }, [api, currentView, documentId, open, comparisonRetry]);
  const readLatestForConflict = (generation: number, operation: number) => {
    setLatestError("");
    void api.current().then(view => {
      if (active(generation) && operation === operationSerial.current) setLatestView(view);
    }).catch(cause => {
      if (active(generation) && operation === operationSerial.current)
        setLatestError(cause instanceof Error ? cause.message : tRef.current("sourceRevisions.loadFailed"));
    });
  };
  const requestPreview = async () => {
    if (!shownView || !editable || !changed || !reason.trim()) return;
    const generation = scope.current.generation;
    const operation = ++operationSerial.current;
    setBusy(true); setError(""); setConflict(null); setPreview(null); pendingSave.current = null;
    const capturedIdentity = identity;
    try {
      const result = await api.preview({ expected_revision: shownView.revision.document.revision,
        sections: actualSections, reason: reason.trim() });
      if (!active(generation) || operation !== operationSerial.current) return;
      if (capturedIdentity === identityRef.current && currentView && result.current && sameDocumentRef(result.current, currentView.current))
        setPreview({ identity: capturedIdentity, result });
      else setError(t("sourceRevisions.changedDuringPreview"));
    } catch (cause) {
      if (!active(generation) || operation !== operationSerial.current) return;
      const detail = conflictDetail(cause);
      setConflict(detail);
      if (detail) readLatestForConflict(generation, operation);
      setError(cause instanceof Error ? cause.message : t("sourceRevisions.previewFailed"));
    } finally { if (active(generation) && operation === operationSerial.current) setBusy(false); }
  };
  const save = async () => {
    if (!shownView || !exactPreview || !editable || !changed || !reason.trim()) return;
    const generation = scope.current.generation;
    const serial = ++operationSerial.current;
    if (pendingSave.current?.identity !== identity)
      pendingSave.current = { identity, operationId: crypto.randomUUID() };
    const operation = pendingSave.current;
    setBusy(true); setError(""); setNotice("");
    try {
      const saved = await api.save({ expected_revision: shownView.revision.document.revision,
        sections: actualSections, reason: reason.trim(), operation_id: operation.operationId });
      if (!active(generation) || serial !== operationSerial.current) return;
      const latest = await loadCurrent(false);
      if (!active(generation) || serial !== operationSerial.current || !latest) return;
      if (!sameDocumentRef(saved.revision.document, saved.current) || !sameDocumentRef(saved.revision.document, latest.current)) {
        setConflict({ message: t("sourceRevisions.newerRevision"), current: latest.current, candidate: saved.revision.document });
        setLatestView(latest);
        setPreview(null);
        return;
      }
      setCurrentView(saved); setShownView(saved);
      setSections(saved.revision.sections);
      setReason(""); setPreview(null); setConflict(null);
      pendingSave.current = null;
      onRevisionStateRef.current?.(!sameDocumentRef(saved.current, saved.original));
      onRevisionSaved?.(saved.current);
      setNotice(t("sourceRevisions.saved"));
      void loadHistory(true);
    } catch (cause) {
      if (!active(generation) || serial !== operationSerial.current) return;
      const detail = conflictDetail(cause);
      setConflict(detail);
      if (detail) { setPreview(null); readLatestForConflict(generation, serial); }
      setError(cause instanceof Error ? cause.message : t("sourceRevisions.saveFailed"));
    } finally { if (active(generation) && serial === operationSerial.current) setBusy(false); }
  };

  const currentChanged = Boolean(currentView && !sameDocumentRef(currentView.current, currentView.original));
  const shownStatus = currentView && shownView ? selectedIsCurrent ? t("sourceRevisions.currentShort") :
    sameDocumentRef(shownView.revision.document, currentView.original) ? t("sourceRevisions.originalShort") :
      t("sourceRevisions.historicalShort") : "";
  return <section className="source-revisions">
    <details open={open} onToggle={event => event.currentTarget.open ? openPanel() : setOpen(false)}>
      <summary>{t("sourceRevisions.title")}{shownStatus && <span className="source-revisions-current">{shownStatus}</span>}
        {!currentView && error && <span className="source-revisions-unavailable">{t("sourceRevisions.unavailable")}</span>}
      </summary>
      {!currentView && <div className="source-revisions-body">
        {currentBusy && <p role="status" className="app-help-text">{t("sourceRevisions.loading")}</p>}
        {error && <><p role="alert" className="app-error-text">{error}</p>
          <AppButton size="sm" onClick={() => void loadCurrent(true)} disabled={currentBusy}>{t("sourceRevisions.retry")}</AppButton></>}
      </div>}
      {currentView && shownView && <div className="source-revisions-body">
        <div className="source-revisions-actions">
          <label className={FORM_LABEL_CLASS} htmlFor="source-revision-select">{t("sourceRevisions.version")}</label>
          <select id="source-revision-select" className={FORM_CONTROL_CLASS} value={shownView.revision.document.revision}
            disabled={busy || changed} onChange={event => void showRevision(event.target.value)}>
            <option value={currentView.current.revision}>{t("sourceRevisions.current")}</option>
            {!sameDocumentRef(currentView.original, currentView.current) && <option value={currentView.original.revision}>{t("sourceRevisions.original")}</option>}
            {history.filter(item => item.document.revision !== currentView.current.revision && item.document.revision !== currentView.original.revision)
              .map(item => <option key={item.document.revision} value={item.document.revision}
                title={item.document.revision}>{displayDate(item.created_at, locale)} · {item.reason.slice(0, 80)} · {briefDocumentRevision(item.document.revision)}</option>)}
          </select>
          <AppButton size="sm" onClick={() => void loadCurrent(false)} disabled={busy}>{t("sourceRevisions.refresh")}</AppButton>
          {nextBefore && <AppButton size="sm" disabled={busy || historyBusy} onClick={() => void loadHistory(false)}>
            {t("sourceRevisions.loadOlder")}</AppButton>}
        </div>
        <p className="source-revisions-meta">{shownView.revision.reason} · {displayDate(shownView.revision.created_at, locale)}</p>
        <details className="source-revisions-details"><summary>{t("sourceRevisions.revisionDetails")}</summary>
          <p>{t("sourceRevisions.exact", { revision: shownView.revision.document.revision, hash: shownView.revision.document.text_sha256 })}</p>
          <p>{t("sourceRevisions.author", { author: shownView.revision.author_id })}</p>
          <p>{t("sourceRevisions.created", { date: shownView.revision.created_at })}</p>
        </details>
        {conflict && <StatusMessage tone="warning" title={t("sourceRevisions.conflict")}>
          <p>{conflict.message}</p><p>{t("sourceRevisions.draftPreserved")}</p>
          {conflict.current && <p>{t("sourceRevisions.latest", { revision: conflict.current.revision })}</p>}
          {latestView && <details><summary>{t("sourceRevisions.latestText")}</summary>
            {latestView.revision.sections.map((text, index) => <pre key={index}>{text}</pre>)}
          </details>}
          {latestError && <><p role="alert">{latestError}</p>
            <AppButton size="sm" onClick={() => readLatestForConflict(scope.current.generation, operationSerial.current)}>
              {t("sourceRevisions.retry")}</AppButton></>}
          <AppButton size="sm" onClick={() => void loadCurrent(true)}>{t("sourceRevisions.loadLatest")}</AppButton>
        </StatusMessage>}
        {error && <p role="alert" className="app-error-text">{error}</p>}
        {notice && <p role="status" className="app-help-text">{notice}</p>}
        {shownView.revision.sections.map((section, index) => <div key={`${shownView.revision.document.revision}:${index}`} className="source-revisions-section">
          <label className={FORM_LABEL_CLASS} htmlFor={`source-section-${index}`}>{t("sourceRevisions.section", { number: index + 1 })}</label>
          <textarea id={`source-section-${index}`} className={FORM_CONTROL_CLASS} value={textareaProjection(sections[index] ?? section).value}
            readOnly={!editable || busy} onChange={event => {
              try {
                const next = [...sections];
                next[index] = applyTextareaEdit(next[index] ?? section, event.target.value);
                setSections(next); invalidate();
              } catch (cause) {
                setError(cause instanceof AmbiguousLineEndingsError ? t("sourceRevisions.mixedLineEndings") :
                  cause instanceof Error ? cause.message : t("sourceRevisions.editFailed"));
              }
            }} />
        </div>)}
        {comparisonView && !sameDocumentRef(comparisonView.revision.document, shownView.revision.document) && <details className="source-revisions-comparison">
          <summary>{t("sourceRevisions.compareOriginal")}</summary>
          {comparisonView.revision.sections.map((text, index) => <div key={index} className="source-revisions-section">
            <h4>{t("sourceRevisions.section", { number: index + 1 })}</h4><pre>{text}</pre>
          </div>)}
        </details>}
        {comparisonError && <StatusMessage tone="error" title={t("sourceRevisions.compareOriginal")}>
          <p role="alert">{comparisonError}</p>
          <AppButton size="sm" onClick={() => setComparisonRetry(value => value + 1)}>{t("sourceRevisions.retry")}</AppButton>
        </StatusMessage>}
        {editable && <div className="source-revisions-edit">
          <label className={FORM_LABEL_CLASS} htmlFor="source-reason">{t("sourceRevisions.reason")}</label>
          <input id="source-reason" className={FORM_CONTROL_CLASS} value={reason} disabled={busy}
            onChange={event => { setReason(event.target.value); invalidate(); }} />
          <div className="source-revisions-actions"><AppButton size="sm" disabled={busy || !changed || !reason.trim()} onClick={() => void requestPreview()}>{t("sourceRevisions.preview")}</AppButton>
            <AppButton size="sm" variant="primary" disabled={busy || !exactPreview} onClick={() => void save()}>{t("sourceRevisions.save")}</AppButton>
            {changed && <AppButton size="sm" disabled={busy} onClick={() => { setSections([...originalSections]); setReason(""); invalidate(); }}>
              {t("sourceRevisions.discardDraft")}</AppButton>}</div>
          {exactPreview && <div className="source-revisions-diff"><h4>{t("sourceRevisions.previewTitle")}</h4><pre>{exactPreview.diff}</pre></div>}
        </div>}
        {!editable && <p className="app-help-text">{t("sourceRevisions.readOnly")}</p>}
      </div>}
    </details>
    {currentChanged && <p className="source-revisions-notice">{t("sourceRevisions.correctionNotice")}</p>}
    {showDerivatives && <SourceDerivativePanel key={documentId} documentId={documentId} currentView={currentView}
      onRefreshSource={() => { void loadCurrent(false); }} />}
  </section>;
}
