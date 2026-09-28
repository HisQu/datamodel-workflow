import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { corpusImportApi, ImportAbsenceAction, ImportCapabilities, ImportPreview, ImportRecipe, ImportRecordPreview, RecentImport } from "../../api/corpusImports";
import AppButton from "../ui/AppButton";
import StatusMessage from "../ui/StatusMessage";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import { ApiError } from "../../utils/apiError";
import CorpusScanControls from "./CorpusScanControls";

interface Props { onActivated: () => void; }

const fields = (value: string): string[] => value.split(",").map(item => item.trim()).filter(Boolean);

export default function CorpusImportPanel({ onActivated }: Props) {
  const { userId } = useAuth();
  return <CorpusImportPanelForOwner key={userId ?? "signed-out"} ownerId={userId} onActivated={onActivated} />;
}

function CorpusImportPanelForOwner({ onActivated, ownerId }: Props & { ownerId: string | null }) {
  const { t } = useTranslation();
  const tRef = useRef(t);
  tRef.current = t;
  const { fetchJSON } = useAuth();
  const api = useMemo(() => corpusImportApi(fetchJSON), [fetchJSON]);
  const [capabilities, setCapabilities] = useState<ImportCapabilities | null>(null);
  const [recent, setRecent] = useState<RecentImport[]>([]);
  const [recentError, setRecentError] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [format, setFormat] = useState<ImportRecipe["format"]>("csv");
  const [idField, setIdField] = useState("id");
  const [textFields, setTextFields] = useState("text");
  const [metadataFields, setMetadataFields] = useState("");
  const [delimiter, setDelimiter] = useState(",");
  const [documentId, setDocumentId] = useState("");
  const [attribution, setAttribution] = useState("");
  const [license, setLicense] = useState("");
  const [connectionId, setConnectionId] = useState("");
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [selectedRowId, setSelectedRowId] = useState<string | null>(null);
  const [record, setRecord] = useState<ImportRecordPreview | null>(null);
  const [absenceReason, setAbsenceReason] = useState("");
  const [absenceNotice, setAbsenceNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef<{ key: string; id: string } | null>(null);
  const pendingAbsence = useRef<{ key: string; id: string } | null>(null);
  const requestSerial = useRef(0);
  const recentSerial = useRef(0);
  const refreshRecent = useCallback(() => {
    const serial = ++recentSerial.current;
    setRecentError("");
    void api.recent().then(value => {
      if (serial === recentSerial.current) setRecent(value.items);
    }).catch(cause => {
      if (serial === recentSerial.current)
        setRecentError(cause instanceof Error ? cause.message : tRef.current("corpus.loadFailed"));
    });
  }, [api]);

  useEffect(() => {
    let live = true;
    void api.capabilities().then(value => { if (live) setCapabilities(value); })
      .catch(cause => { if (live) setError(cause instanceof Error ? cause.message : tRef.current("corpus.loadFailed")); });
    refreshRecent();
    const requests = requestSerial;
    const recentRequests = recentSerial;
    return () => { live = false; ++requests.current; ++recentRequests.current; };
  }, [api, refreshRecent]);

  const recipe: ImportRecipe = format === "text"
    ? { version: 1, format, document_id: documentId.trim() }
    : { version: 1, format, id_field: idField.trim(), text_fields: fields(textFields),
      metadata_fields: fields(metadataFields), ...(format === "csv" ? { csv_delimiter: delimiter } : {}) };
  const validRecipe = format === "text" ? Boolean(documentId.trim()) : Boolean(idField.trim() && fields(textFields).length);
  const chosenConnection = capabilities?.connections.find(item => item.id === connectionId) ?? capabilities?.connections[0];
  const chosenConnectionRef = useRef(chosenConnection?.id);
  chosenConnectionRef.current = chosenConnection?.id;
  const openScanReview = (result: ImportPreview) => {
    if (result.owner_id !== ownerId || result.source.connection_id !== chosenConnectionRef.current) return;
    ++requestSerial.current;
    setBusy(false); setPreview(result); setRecord(null); setSelectedRowId(null); setError("");
    setAbsenceReason(""); setAbsenceNotice(""); pendingAbsence.current = null;
    refreshRecent();
  };
  const stage = async (kind: "file" | "mongo") => {
    if (busy || (kind === "file" && (!file || !validRecipe)) || (kind === "mongo" && !chosenConnection)) return;
    const key = kind === "file"
      ? JSON.stringify([file?.name, file?.size, file?.lastModified, recipe, attribution, license])
      : JSON.stringify([kind, chosenConnection?.id]);
    if (pending.current?.key !== key) pending.current = { key, id: crypto.randomUUID() };
    const serial = ++requestSerial.current;
    setBusy(true); setError(""); setPreview(null); setRecord(null); setSelectedRowId(null);
    setAbsenceReason(""); setAbsenceNotice(""); pendingAbsence.current = null;
    try {
      const result = kind === "file"
        ? await api.upload(file!, recipe, pending.current.id, {
          ...(attribution.trim() ? { attribution: attribution.trim() } : {}),
          ...(license.trim() ? { license: license.trim() } : {}),
        })
        : await api.mongo(chosenConnection!.id, pending.current.id);
      if (serial === requestSerial.current) { setPreview(result); pending.current = null; refreshRecent(); }
    } catch (cause) { if (serial === requestSerial.current) setError(cause instanceof Error ? cause.message : t("corpus.stageFailed")); }
    finally { if (serial === requestSerial.current) setBusy(false); }
  };
  const refreshReview = async (id: string, serial: number): Promise<ImportPreview | null> => {
    const latest = await api.import(id);
    if (serial !== requestSerial.current) return null;
    setPreview(latest); setRecord(null); setSelectedRowId(null);
    setAbsenceReason(""); setAbsenceNotice(""); pendingAbsence.current = null;
    return latest;
  };
  const recoverStaleReviewRows = async (id: string, serial: number, message = "corpus.reviewRowsStale") => {
    try {
      if (await refreshReview(id, serial)) setError(t(message));
    } catch (cause) {
      if (serial === requestSerial.current)
        setError(cause instanceof Error ? cause.message : t("corpus.loadFailed"));
    }
  };
  const resume = async (id: string) => {
    const serial = ++requestSerial.current;
    setBusy(true); setError(""); setPreview(null); setRecord(null); setSelectedRowId(null);
    setAbsenceReason(""); setAbsenceNotice(""); pendingAbsence.current = null;
    try { await refreshReview(id, serial); }
    catch (cause) { if (serial === requestSerial.current) setError(cause instanceof Error ? cause.message : t("corpus.loadFailed")); }
    finally { if (serial === requestSerial.current) setBusy(false); }
  };
  const inspect = async (id: string) => {
    if (!preview || busy) return;
    const serial = ++requestSerial.current;
    setSelectedRowId(id); setRecord(null); setError(""); setAbsenceReason(""); setAbsenceNotice("");
    pendingAbsence.current = null;
    try { const result = await api.record(preview.import_id, id); if (serial === requestSerial.current) setRecord(result); }
    catch (cause) { if (serial === requestSerial.current) setError(cause instanceof Error ? cause.message : t("corpus.loadFailed")); }
  };
  const loadMoreRows = async () => {
    const after = preview?.rows_next_after;
    if (!after || busy) return;
    const reviewed = preview;
    const serial = ++requestSerial.current;
    setBusy(true); setError("");
    try {
      const page = await api.rows(reviewed.import_id, reviewed.preview_sha256, after);
      if (serial !== requestSerial.current) return;
      setPreview(current => current?.import_id === reviewed.import_id &&
        current.preview_sha256 === reviewed.preview_sha256 ? {
          ...current, rows: [...current.rows, ...page.items],
          rows_next_after: page.next_after, rows_truncated: page.next_after !== null,
        } : current);
    } catch (cause) {
      if (serial !== requestSerial.current) return;
      if (cause instanceof ApiError && cause.status === 409)
        await recoverStaleReviewRows(reviewed.import_id, serial);
      else setError(cause instanceof Error ? cause.message : t("corpus.loadFailed"));
    } finally { if (serial === requestSerial.current) setBusy(false); }
  };
  const decideAbsence = async (action: ImportAbsenceAction) => {
    if (!preview || !record || record.proposed !== null || !selectedRowId ||
      preview.source.kind !== "installed_mongo" || preview.state !== "staged" ||
      !preview.activation_ready || preview.owner_id !== ownerId || !absenceReason.trim() || busy) return;
    const reviewed = preview;
    const documentId = selectedRowId;
    const reason = absenceReason.trim();
    const key = JSON.stringify([reviewed.import_id, reviewed.preview_sha256, documentId, action, reason]);
    if (pendingAbsence.current?.key !== key)
      pendingAbsence.current = { key, id: crypto.randomUUID() };
    const operationId = pendingAbsence.current.id;
    const serial = ++requestSerial.current;
    setBusy(true); setError(""); setAbsenceNotice("");
    try {
      const saved = await api.decideAbsence(reviewed.import_id, {
        operation_id: operationId, document_id: documentId, action, reason,
        expected_preview_sha256: reviewed.preview_sha256,
      });
      if (serial !== requestSerial.current) return;
      setPreview(current => current?.import_id === reviewed.import_id &&
        current.preview_sha256 === reviewed.preview_sha256 ? {
          ...current, preview_sha256: saved.preview_sha256,
          counts: { ...current.counts, ...saved.counts,
            conflict: current.counts.conflict + saved.conflict_delta },
          rows: current.rows.map(row => row.document_id === documentId ? saved.row : row),
        } : current);
      setRecord(current => current?.document_id === documentId ?
        { ...current, absence_decision: saved.decision } : current);
      setAbsenceReason(""); setAbsenceNotice(t("corpus.absenceSaved"));
      pendingAbsence.current = null;
    } catch (cause) {
      if (serial !== requestSerial.current) return;
      if (cause instanceof ApiError && cause.status === 409)
        await recoverStaleReviewRows(reviewed.import_id, serial, "corpus.absenceStale");
      else setError(cause instanceof Error ? cause.message : t("corpus.absenceFailed"));
    } finally { if (serial === requestSerial.current) setBusy(false); }
  };
  const activate = async () => {
    if (!preview || !preview.activation_ready || preview.state !== "staged" ||
      preview.counts.conflict || preview.counts.unresolved_removal || busy) return;
    const reviewed = preview;
    const serial = ++requestSerial.current;
    setBusy(true); setError("");
    try {
      const result = await api.activate(reviewed.import_id, reviewed.preview_sha256);
      if (serial !== requestSerial.current) return;
      setPreview(result); pending.current = null; refreshRecent(); onActivated();
    } catch (cause) {
      try {
        const latest = await refreshReview(reviewed.import_id, serial);
        if (!latest) return;
        if (latest.state === "activated") { pending.current = null; refreshRecent(); onActivated(); }
        else {
          setError(cause instanceof Error ? cause.message : t("corpus.activateFailed")); }
      } catch { if (serial === requestSerial.current) setError(cause instanceof Error ? cause.message : t("corpus.activateFailed")); }
    } finally { if (serial === requestSerial.current) setBusy(false); }
  };

  return <section className="space-y-4" aria-label={t("corpus.importTitle")}>
    <p className="app-help-text">{t("corpus.importHelp")}</p>
    {error && <p className="app-error-text" role="alert">{error}</p>}
    {!capabilities && !error && <p role="status">{t("common.loading")}</p>}
    {capabilities && !capabilities.can_import && <p>{t("corpus.importUnavailable")}</p>}
    {capabilities?.can_import && <>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-3">
          <h3 className="app-title font-semibold">{t("corpus.fileUpload")}</h3>
          <label className={FORM_LABEL_CLASS} htmlFor="corpus-file">{t("corpus.file")}</label>
          <input id="corpus-file" className={FORM_CONTROL_CLASS} type="file" accept=".csv,.json,.txt,text/plain,application/json,text/csv"
            onChange={event => { setFile(event.target.files?.[0] ?? null); pending.current = null; }} />
          <p className="app-help-text">{t("corpus.encodingHelp")}</p>
          {file && file.size > capabilities.max_bytes && <p className="app-error-text">{t("corpus.tooLarge", { bytes: capabilities.max_bytes })}</p>}
          <label className={FORM_LABEL_CLASS} htmlFor="corpus-format">{t("corpus.format")}</label>
          <select id="corpus-format" className={FORM_CONTROL_CLASS} value={format} onChange={event => setFormat(event.target.value as ImportRecipe["format"])}>
            {capabilities.formats.map(item => <option key={item} value={item}>{item.toUpperCase()}</option>)}
          </select>
          {format === "text" ? <><label className={FORM_LABEL_CLASS} htmlFor="corpus-document-id">{t("corpus.documentId")}</label>
            <input id="corpus-document-id" className={FORM_CONTROL_CLASS} value={documentId} onChange={event => setDocumentId(event.target.value)} /></> : <>
            <label className={FORM_LABEL_CLASS} htmlFor="corpus-id-field">{t("corpus.idField")}</label>
            <input id="corpus-id-field" className={FORM_CONTROL_CLASS} value={idField} onChange={event => setIdField(event.target.value)} />
            <label className={FORM_LABEL_CLASS} htmlFor="corpus-text-fields">{t("corpus.textFields")}</label>
            <input id="corpus-text-fields" className={FORM_CONTROL_CLASS} value={textFields} onChange={event => setTextFields(event.target.value)} />
            <label className={FORM_LABEL_CLASS} htmlFor="corpus-metadata-fields">{t("corpus.metadataFields")}</label>
            <input id="corpus-metadata-fields" className={FORM_CONTROL_CLASS} value={metadataFields} onChange={event => setMetadataFields(event.target.value)} />
            {format === "csv" && <><label className={FORM_LABEL_CLASS} htmlFor="corpus-delimiter">{t("corpus.delimiter")}</label>
              <input id="corpus-delimiter" className={FORM_CONTROL_CLASS} maxLength={1} value={delimiter} onChange={event => setDelimiter(event.target.value)} /></>}
          </>}
          <label className={FORM_LABEL_CLASS} htmlFor="corpus-attribution">{t("corpus.attribution")}</label>
          <input id="corpus-attribution" className={FORM_CONTROL_CLASS} value={attribution} onChange={event => setAttribution(event.target.value)} />
          <label className={FORM_LABEL_CLASS} htmlFor="corpus-license">{t("corpus.license")}</label>
          <input id="corpus-license" className={FORM_CONTROL_CLASS} value={license} onChange={event => setLicense(event.target.value)} />
          <AppButton variant="primary" disabled={busy || !file || file.size > capabilities.max_bytes || !validRecipe}
            onClick={() => void stage("file")}>{t("corpus.reviewImport")}</AppButton>
        </div>
        <div className="space-y-3">
          <h3 className="app-title font-semibold">{t("corpus.mongoImport")}</h3>
          <p className="app-help-text">{t("corpus.mongoLimit", { count: chosenConnection?.max_records ?? capabilities.max_records })}</p>
          {capabilities.connections.length ? <>
            <label className={FORM_LABEL_CLASS} htmlFor="corpus-connection">{t("corpus.connection")}</label>
            <select id="corpus-connection" className={FORM_CONTROL_CLASS} value={chosenConnection?.id ?? ""}
              onChange={event => { ++requestSerial.current; setConnectionId(event.target.value); pending.current = null;
                pendingAbsence.current = null; setAbsenceReason(""); setAbsenceNotice("");
                setBusy(false); setPreview(null); setRecord(null); setSelectedRowId(null); }}>
              {capabilities.connections.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
            </select>
            <AppButton disabled={busy} onClick={() => void stage("mongo")}>{t("corpus.reviewImport")}</AppButton>
            {capabilities.can_scan && ownerId && chosenConnection && <CorpusScanControls
              key={`${ownerId}:${chosenConnection.id}`} api={api} ownerId={ownerId}
              connectionId={chosenConnection.id} onReview={openScanReview} />}
          </> : <p className="app-help-text">{t("corpus.noConnections")}</p>}
        </div>
      </div>
      {recentError && <StatusMessage tone="error" title={t("corpus.recentImports")}>
        <p role="alert">{recentError}</p>
        <AppButton size="sm" onClick={refreshRecent}>{t("corpus.retry")}</AppButton>
      </StatusMessage>}
      {recent.length > 0 && <details className="app-divider-top pt-4">
        <summary className="app-title cursor-pointer font-semibold">{t("corpus.recentImports")} ({recent.length})</summary>
        <div className="mt-2 space-y-2">{recent.map(item => <button type="button" key={item.import_id} disabled={busy}
          className="block app-text text-left" onClick={() => void resume(item.import_id)}>
          {item.source.locator} · {item.state === "staged" ? t("corpus.staged") : t("corpus.activatedShort")}
        </button>)}</div>
      </details>}
      {preview && <div className="space-y-3 app-divider-top pt-4">
        <h3 className="app-title font-semibold">{t("corpus.reviewTitle")}</h3>
        <p>{t("corpus.reviewCounts", preview.counts)}</p>
        {preview.source.kind === "installed_mongo" && <p className="app-help-text">{t("corpus.absenceCounts", {
          kept: preview.counts.kept_absent ?? 0, excluded: preview.counts.excluded_absent ?? 0,
        })}</p>}
        {Boolean(preview.counts.unresolved_removal) && <StatusMessage tone="warning">{t("corpus.unresolvedRemovals", {
          count: preview.counts.unresolved_removal,
        })}</StatusMessage>}
        {!preview.activation_ready && <StatusMessage tone="warning">{t("corpus.incompleteSourcePage")}</StatusMessage>}
        {preview.rows_truncated && <p className="app-help-text">{t(
          preview.activation_ready ? "corpus.rowsTruncated" : "corpus.pageRowsTruncated",
          { count: preview.rows.length }
        )}</p>}
        <details className="app-help-text"><summary className="cursor-pointer">{t("corpus.sourceDetails")}</summary>
          <dl className="mt-2 space-y-1">
            <div><dt className="inline font-semibold">{t("corpus.sourceLocator")}: </dt><dd className="inline break-all">{preview.source.locator}</dd></div>
            <div><dt className="inline font-semibold">{t("corpus.retrievedAt")}: </dt><dd className="inline">{new Date(preview.retrieved_at ?? preview.created_at).toLocaleString()}</dd></div>
            {preview.recipe && <>
              <div><dt className="inline font-semibold">{t("corpus.format")}: </dt><dd className="inline">{preview.recipe.format.toUpperCase()}</dd></div>
              {preview.recipe.id_field && <div><dt className="inline font-semibold">{t("corpus.idField")}: </dt><dd className="inline">{preview.recipe.id_field}</dd></div>}
              {preview.recipe.text_fields?.length ? <div><dt className="inline font-semibold">{t("corpus.selectedTextFields")}: </dt><dd className="inline">{preview.recipe.text_fields.join(", ")}</dd></div> : null}
              {preview.recipe.document_id && <div><dt className="inline font-semibold">{t("corpus.documentId")}: </dt><dd className="inline">{preview.recipe.document_id}</dd></div>}
            </>}
            {preview.rights?.attribution && <div><dt className="inline font-semibold">{t("corpus.attributionDetail")}: </dt><dd className="inline">{preview.rights.attribution}</dd></div>}
            {preview.rights?.license && <div><dt className="inline font-semibold">{t("corpus.licenseDetail")}: </dt><dd className="inline">{preview.rights.license}</dd></div>}
          </dl>
        </details>
        <p className="app-help-text">{t("corpus.reviewNote")}</p>
        {preview.counts.conflict > 0 && <StatusMessage tone="warning" title={t("corpus.conflicts")}>{t("corpus.conflictHelp")}</StatusMessage>}
        <div className="max-h-64 overflow-auto app-divide-y">
          {preview.rows.map(row =>
            <button type="button" key={row.document_id} disabled={busy} onClick={() => void inspect(row.document_id)}
              className="block w-full py-2 text-left app-text" aria-pressed={selectedRowId === row.document_id}>
              <strong>{row.document_id}</strong> · {t(`corpus.${row.status}`)}
            </button>)}
        </div>
        {preview.rows_next_after && <AppButton disabled={busy} onClick={() => void loadMoreRows()}>{t("corpus.loadMoreReviewRows")}</AppButton>}
        {record && <div className="space-y-2" aria-label={t("corpus.recordPreview")}>
          <h4 className="app-title font-semibold">{record.document_id}</h4>
          {record.proposed ? <>
            <p className="app-help-text">{t("corpus.proposed")}</p>
            {record.proposed.sections.map((section, index) => <pre key={index} className="whitespace-pre-wrap break-words app-card p-2">{section}</pre>)}
            {record.current && <details><summary>{t("corpus.current")}</summary>{record.current.sections.map((section, index) => <pre key={index} className="whitespace-pre-wrap break-words">{section}</pre>)}</details>}
            {record.base && <details><summary>{t("corpus.base")}</summary>{record.base.sections.map((section, index) => <pre key={index} className="whitespace-pre-wrap break-words">{section}</pre>)}</details>}
          </> : <>
            <StatusMessage tone="warning">{t("corpus.absentSource")}</StatusMessage>
            {record.base && <div><h5 className="font-semibold">{t("corpus.priorSource")}</h5>
              <p className="app-help-text break-all">{record.base.document.revision}</p>
              {record.base.sections.map((section, index) => <pre key={index} className="whitespace-pre-wrap break-words app-card p-2">{section}</pre>)}</div>}
            {record.current ? <div><h5 className="font-semibold">{t("corpus.current")}</h5>
              <p className="app-help-text break-all">{record.current.document.revision}</p>
              {record.current.sections.map((section, index) => <pre key={index} className="whitespace-pre-wrap break-words app-card p-2">{section}</pre>)}</div> :
              <p className="app-help-text">{t("corpus.noCurrentSource")}</p>}
            {record.absence_decision && <p className="app-help-text">{t("corpus.absenceAudit", {
              action: t(`corpus.${record.absence_decision.action === "keep" ? "kept_absent" : "excluded_absent"}`),
              actor: record.absence_decision.actor_id, reason: record.absence_decision.reason,
            })}</p>}
            {record.absence_decision && <p className="app-help-text break-all">{record.absence_decision.reviewed_document
              ? t("corpus.reviewedSource", { revision: record.absence_decision.reviewed_document.revision })
              : t("corpus.reviewedNoCurrent")}</p>}
            {record.absence_decision && preview.rows.find(row => row.document_id === record.document_id)?.status === "conflict" &&
              <StatusMessage tone="warning">{t("corpus.absenceReviewChanged")}</StatusMessage>}
            {preview.state === "staged" && preview.activation_ready && preview.source.kind === "installed_mongo" &&
              preview.owner_id === ownerId && <div className="space-y-2">
                <label className={FORM_LABEL_CLASS} htmlFor="absence-reason">{t("corpus.absenceReason")}</label>
                <input id="absence-reason" className={FORM_CONTROL_CLASS} maxLength={2000} value={absenceReason}
                  disabled={busy} onChange={event => setAbsenceReason(event.target.value)} />
                <div className="flex flex-wrap gap-2">
                  <AppButton size="sm" disabled={busy || !absenceReason.trim()} onClick={() => void decideAbsence("keep")}>{t("corpus.keepAbsent")}</AppButton>
                  <AppButton size="sm" disabled={busy || !absenceReason.trim()} onClick={() => void decideAbsence("exclude")}>{t("corpus.excludeAbsent")}</AppButton>
                </div>
                {absenceNotice && <p role="status" className="app-help-text">{absenceNotice}</p>}
              </div>}
          </>}
          {Object.keys(record.metadata).length > 0 && <details><summary>{t("corpus.metadata")}</summary>
            <dl>{Object.entries(record.metadata).map(([name, value]) => <div key={name} className="py-1">
              <dt className="font-semibold">{name}</dt><dd className="break-words">{String(value)}</dd>
            </div>)}</dl>
          </details>}
        </div>}
        {preview.state === "staged" && preview.activation_ready ? <AppButton variant="primary" disabled={busy || preview.counts.conflict > 0 || Boolean(preview.counts.unresolved_removal) || !record}
          onClick={() => void activate()}>{t("corpus.activate")}</AppButton> :
          preview.state === "activated" ? <StatusMessage tone="success">{t("corpus.activated")}</StatusMessage> : null}
      </div>}
    </>}
  </section>;
}
