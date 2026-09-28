import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { corpusDerivativeApi, SegmentationProposal, StoredDerivative, StoredDerivativeSummary } from "../../api/corpusDerivatives";
import { SourceView } from "../../api/sourceRevisions";
import { sameDocumentRef } from "../../types/documentRef";
import { ApiError } from "../../utils/apiError";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import "./sourceRevision.css";

function isCurrent(item: StoredDerivative | StoredDerivativeSummary, view: SourceView | null): boolean {
  return Boolean(view && item.current_source && sameDocumentRef(item.derivative.source, view.current));
}

function SegmentList({ proposal }: { proposal: SegmentationProposal }) {
  const { t } = useTranslation();
  return <div className="source-derivatives-segments">
    <p className="source-revisions-meta">{t("sourceDerivatives.parent", {
      revision: proposal.source.revision, hash: proposal.source.text_sha256 })}</p>
    <p className="source-revisions-meta">{t("sourceDerivatives.segmentCount", { count: proposal.segments.length })}</p>
    {proposal.segments.map(segment => <div className="source-derivatives-segment" key={segment.reference.segment_id}>
        <strong>{segment.reference.segment_id}</strong>
        <span className="source-revisions-meta">{t("sourceDerivatives.span", {
          start: segment.reference.start, end: segment.reference.end })}</span>
        <pre>{segment.text}</pre>
      </div>)}
  </div>;
}

interface Props {
  documentId: string;
  currentView: SourceView | null;
  onRefreshSource: () => void;
}

export default function SourceDerivativePanel({ documentId, currentView, onRefreshSource }: Props) {
  const { t } = useTranslation();
  const { fetchJSON } = useAuth();
  const api = useMemo(() => corpusDerivativeApi(fetchJSON, documentId), [fetchJSON, documentId]);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<StoredDerivativeSummary[]>([]);
  const [nextBefore, setNextBefore] = useState<string | null>(null);
  const [listBusy, setListBusy] = useState(false);
  const [listError, setListError] = useState("");
  const [retryReset, setRetryReset] = useState(true);
  const [name, setName] = useState("");
  const [recipeKey, setRecipeKey] = useState("");
  const [reason, setReason] = useState("");
  const [preview, setPreview] = useState<{ identity: string; result: SegmentationProposal } | null>(null);
  const [selected, setSelected] = useState<StoredDerivative | null>(null);
  const [detailBusy, setDetailBusy] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const serial = useRef(0);
  const listSerial = useRef(0);
  const detailSerial = useRef(0);
  const mounted = useRef(true);
  useEffect(() => {
    const mountedRef = mounted;
    const requestSerial = serial;
    const historySerial = listSerial;
    const selectedSerial = detailSerial;
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      ++requestSerial.current;
      ++historySerial.current;
      ++selectedSerial.current;
    };
  }, []);

  const recipes = currentView?.derivative_recipes ?? [];
  const selectedRecipe = recipeKey ? recipes.find(recipe => `${recipe.kind}:${recipe.version}` === recipeKey) : recipes[0];
  const identity = JSON.stringify([currentView?.current.revision, currentView?.current.text_sha256,
    name.trim(), selectedRecipe?.kind, selectedRecipe?.version]);
  const exactPreview = currentView && preview?.identity === identity && sameDocumentRef(preview.result.source, currentView.current)
    ? preview.result : null;
  const canPrepare = Boolean(currentView?.can_edit && currentView.activated);

  const loadItems = async (reset: boolean) => {
    if (!reset && !nextBefore) return;
    const token = ++listSerial.current;
    setListBusy(true); setListError("");
    try {
      const response = await api.list(reset ? undefined : nextBefore!);
      if (mounted.current && token === listSerial.current) {
        setItems(previous => reset ? response.items : [...previous, ...response.items.filter(item =>
          !previous.some(saved => saved.derivative.name === item.derivative.name &&
            saved.derivative.revision === item.derivative.revision))]);
        setNextBefore(response.next_before ?? null);
      }
    } catch (cause) {
      if (mounted.current && token === listSerial.current) {
        setListError(cause instanceof Error ? cause.message : t("sourceDerivatives.loadFailed"));
        setRetryReset(reset);
      }
    } finally { if (mounted.current && token === listSerial.current) setListBusy(false); }
  };

  const inspect = async (item: StoredDerivativeSummary) => {
    const token = ++detailSerial.current;
    setDetailBusy(true); setDetailError(""); setSelected(null);
    try {
      const exact = await api.detail(item.derivative.name, item.derivative.revision);
      if (!mounted.current || token !== detailSerial.current) return;
      setSelected(exact);
    } catch (cause) {
      if (mounted.current && token === detailSerial.current)
        setDetailError(cause instanceof Error ? cause.message : t("sourceDerivatives.loadFailed"));
    } finally { if (mounted.current && token === detailSerial.current) setDetailBusy(false); }
  };

  const requestPreview = async () => {
    if (!canPrepare || !currentView || !selectedRecipe || !name.trim()) return;
    const token = ++serial.current;
    setBusy(true); setError(""); setNotice(""); setPreview(null);
    try {
      const result = await api.preview({ expected_revision: currentView.current.revision,
        name: name.trim(), recipe_kind: selectedRecipe.kind, recipe_version: selectedRecipe.version });
      if (mounted.current && token === serial.current) {
        if (sameDocumentRef(result.current, currentView.current) &&
            sameDocumentRef(result.proposal.source, currentView.current))
          setPreview({ identity, result: result.proposal });
        else setError(t("sourceDerivatives.previewStale"));
      }
    } catch (cause) {
      if (mounted.current && token === serial.current) {
        setError(cause instanceof Error ? cause.message : t("sourceDerivatives.previewFailed"));
        if (cause instanceof ApiError && cause.status === 409) onRefreshSource();
      }
    } finally { if (mounted.current && token === serial.current) setBusy(false); }
  };

  const save = async () => {
    if (!canPrepare || !currentView || !exactPreview || !selectedRecipe || !reason.trim()) return;
    const token = ++serial.current;
    setBusy(true); setError(""); setNotice("");
    try {
      const saved = await api.save({ expected_revision: currentView.current.revision,
        name: name.trim(), recipe_kind: selectedRecipe.kind, recipe_version: selectedRecipe.version,
        reason: reason.trim() });
      if (!mounted.current || token !== serial.current) return;
      setSelected(saved); setPreview(null); setName(""); setReason("");
      setNotice(t("sourceDerivatives.saved"));
      void loadItems(true);
    } catch (cause) {
      if (mounted.current && token === serial.current) {
        setError(cause instanceof Error ? cause.message : t("sourceDerivatives.saveFailed"));
        if (cause instanceof ApiError && cause.status === 409) onRefreshSource();
      }
    } finally { if (mounted.current && token === serial.current) setBusy(false); }
  };

  return <details className="source-derivatives" open={open}
    onToggle={event => { const next = event.currentTarget.open; setOpen(next); if (next) void loadItems(true); }}>
    <summary>{t("sourceDerivatives.title")}</summary>
    <div className="source-derivatives-body">
      {listBusy && <p role="status" className="app-help-text">{t("sourceDerivatives.loading")}</p>}
      {listError && <p role="alert" className="app-error-text">{listError}</p>}
      {listError && <AppButton size="sm" onClick={() => void loadItems(retryReset)}>{t("sourceDerivatives.retry")}</AppButton>}
      {!listBusy && !listError && items.length === 0 && <p className="app-help-text">{t("sourceDerivatives.none")}</p>}
      {items.length > 0 && <div className="source-derivatives-history">
        {items.map(item => <AppButton key={`${item.derivative.name}:${item.derivative.revision}`} size="sm"
          onClick={() => void inspect(item)} disabled={detailBusy}>
          {item.derivative.name} ({item.derivative.revision.slice(0, 8)}) · {t("sourceDerivatives.segmentCount", {
            count: item.derivative.segment_count })} · {currentView === null
            ? t("sourceDerivatives.sourceUnavailable") : isCurrent(item, currentView)
              ? t("sourceDerivatives.current") : t("sourceDerivatives.stale")}
        </AppButton>)}
      </div>}
      {nextBefore && <AppButton size="sm" disabled={listBusy} onClick={() => void loadItems(false)}>
        {t("sourceDerivatives.loadOlder")}</AppButton>}
      {detailBusy && <p role="status" className="app-help-text">{t("sourceDerivatives.loading")}</p>}
      {detailError && <p role="alert" className="app-error-text">{detailError}</p>}
      {selected && <section className="source-derivatives-inspected">
        <h4>{selected.derivative.name}</h4>
        <p className="source-revisions-meta">{t("sourceDerivatives.version", {
          revision: selected.derivative.revision })}</p>
        <p className="source-revisions-meta">{t("sourceDerivatives.method", {
          name: recipes.find(recipe => recipe.kind === selected.derivative.recipe_kind &&
            recipe.version === selected.derivative.recipe_version)?.label ?? selected.derivative.recipe_kind,
          version: selected.derivative.recipe_version })}</p>
        <p className="source-revisions-meta">{currentView === null
          ? t("sourceDerivatives.sourceUnavailable") : isCurrent(selected, currentView)
            ? t("sourceDerivatives.current") : t("sourceDerivatives.stale")}</p>
        <p className="source-revisions-meta">{t("sourceDerivatives.reviewed", {
          reviewer: selected.derivative.reviewed_by, reason: selected.derivative.review_reason })}</p>
        <SegmentList proposal={selected.derivative} />
      </section>}
      {canPrepare && <div className="source-derivatives-create">
        <label className={FORM_LABEL_CLASS} htmlFor="derivative-name">{t("sourceDerivatives.name")}</label>
        <input id="derivative-name" className={FORM_CONTROL_CLASS} maxLength={200} value={name}
          onChange={event => { setName(event.target.value); setPreview(null); setError(""); }} />
        <label className={FORM_LABEL_CLASS} htmlFor="derivative-recipe">{t("sourceDerivatives.recipe")}</label>
        <select id="derivative-recipe" className={FORM_CONTROL_CLASS} value={selectedRecipe ? `${selectedRecipe.kind}:${selectedRecipe.version}` : ""}
          disabled={recipes.length === 0} onChange={event => { setRecipeKey(event.target.value); setPreview(null); setError(""); }}>
          {recipes.length === 0 && <option value="">{t("sourceDerivatives.noRecipes")}</option>}
          {recipes.map(recipe => <option key={`${recipe.kind}:${recipe.version}`} value={`${recipe.kind}:${recipe.version}`}>
            {recipe.label}</option>)}
        </select>
        {selectedRecipe && <p className="app-help-text">{selectedRecipe.description}</p>}
        <div className="source-revisions-actions">
          <AppButton size="sm" disabled={busy || !selectedRecipe || !name.trim()} onClick={() => void requestPreview()}>
            {t("sourceDerivatives.preview")}</AppButton>
        </div>
        {exactPreview && <div className="source-derivatives-preview">
          <h4>{t("sourceDerivatives.previewTitle")}</h4>
          <SegmentList proposal={exactPreview} />
          <label className={FORM_LABEL_CLASS} htmlFor="derivative-reason">{t("sourceDerivatives.reason")}</label>
          <input id="derivative-reason" className={FORM_CONTROL_CLASS} maxLength={2000} value={reason}
            onChange={event => setReason(event.target.value)} />
          <AppButton size="sm" variant="primary" disabled={busy || !reason.trim()} onClick={() => void save()}>
            {t("sourceDerivatives.save")}</AppButton>
        </div>}
        {preview && !exactPreview && <p role="alert" className="app-error-text">{t("sourceDerivatives.previewStale")}</p>}
        {error && <p role="alert" className="app-error-text">{error}</p>}
        {notice && <p role="status" className="app-help-text">{notice}</p>}
      </div>}
    </div>
  </details>;
}
