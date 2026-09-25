import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { corpusImportApi, ImportPreview, ImportScan } from "../../api/corpusImports";
import AppButton from "../ui/AppButton";
import StatusMessage from "../ui/StatusMessage";

interface Props {
  api: ReturnType<typeof corpusImportApi>;
  ownerId: string;
  connectionId: string;
  onReview: (preview: ImportPreview) => void;
}

const pendingKey = (ownerId: string, connectionId: string) =>
  `corpus-scan-pending:${ownerId}:${connectionId}`;

function pendingOperation(key: string): string | null {
  try { return sessionStorage.getItem(key); } catch { return null; }
}

function savePendingOperation(key: string, operationId: string | null) {
  try {
    if (operationId) sessionStorage.setItem(key, operationId);
    else sessionStorage.removeItem(key);
  } catch { /* A live retry still uses the same in-memory operation ID. */ }
}

export default function CorpusScanControls({ api, ownerId, connectionId, onReview }: Props) {
  const { t } = useTranslation();
  const tRef = useRef(t);
  tRef.current = t;
  const key = pendingKey(ownerId, connectionId);
  const pending = useRef(pendingOperation(key));
  const serial = useRef(0);
  const [scans, setScans] = useState<ImportScan[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [nextAfter, setNextAfter] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const selected = useMemo(() => scans.find(scan => scan.scan_id === selectedId) ?? null, [scans, selectedId]);
  const belongsHere = (scan: ImportScan) => scan.owner_id === ownerId && scan.connection_id === connectionId;
  const upsert = (scan: ImportScan) => setScans(current => [scan, ...current.filter(item => item.scan_id !== scan.scan_id)]);

  const load = useCallback(async (after?: string) => {
    const request = ++serial.current;
    setBusy(true); setError("");
    try {
      const page = await api.scans(after);
      if (request !== serial.current) return;
      const matching = page.items.filter(scan => scan.owner_id === ownerId && scan.connection_id === connectionId);
      setScans(current => after ? [...current, ...matching.filter(scan => !current.some(item => item.scan_id === scan.scan_id))]
        : matching);
      setNextAfter(page.next_after);
      if (!after) setSelectedId(current => current && matching.some(scan => scan.scan_id === current) ? current
        : matching.find(scan => scan.operation_id === pending.current)?.scan_id ?? matching[0]?.scan_id ?? null);
      else setSelectedId(current => current ?? matching.find(scan => scan.operation_id === pending.current)?.scan_id
        ?? matching[0]?.scan_id ?? null);
      if (matching.some(scan => scan.operation_id === pending.current)) {
        pending.current = null; savePendingOperation(key, null);
      }
    } catch (cause) {
      if (request === serial.current) setError(cause instanceof Error ? cause.message : tRef.current("corpus.scanLoadFailed"));
    } finally { if (request === serial.current) setBusy(false); }
  }, [api, connectionId, key, ownerId]);

  useEffect(() => {
    void load();
    const requests = serial;
    return () => { ++requests.current; };
  }, [load]);

  const start = async () => {
    if (busy) return;
    const operationId = pending.current ?? crypto.randomUUID();
    pending.current = operationId; savePendingOperation(key, operationId);
    const request = ++serial.current;
    setBusy(true); setError("");
    try {
      const scan = await api.startScan(connectionId, operationId);
      if (request !== serial.current) return;
      if (!belongsHere(scan)) { setError(t("corpus.scanStartFailed")); return; }
      upsert(scan); setSelectedId(scan.scan_id);
      pending.current = null; savePendingOperation(key, null);
    } catch (cause) {
      if (request === serial.current) setError(cause instanceof Error ? cause.message : t("corpus.scanStartFailed"));
    } finally { if (request === serial.current) setBusy(false); }
  };

  const update = async (action: "status" | "resume" | "stop") => {
    if (!selected || busy) return;
    const request = ++serial.current;
    setBusy(true); setError("");
    try {
      const scan = action === "status" ? await api.scanStatus(selected.scan_id)
        : action === "resume" ? await api.resumeScan(selected.scan_id) : await api.stopScan(selected.scan_id);
      if (request === serial.current && belongsHere(scan) && scan.scan_id === selected.scan_id) upsert(scan);
    } catch (cause) {
      if (request === serial.current) setError(cause instanceof Error ? cause.message : t("corpus.scanActionFailed"));
    } finally { if (request === serial.current) setBusy(false); }
  };

  const review = async () => {
    if (!selected || busy || !["terminal", "sealed"].includes(selected.status)) return;
    const request = ++serial.current;
    setBusy(true); setError("");
    try {
      const preview = selected.status === "terminal" ? await api.sealScan(selected.scan_id)
        : await api.import(selected.generation_import_id ?? selected.scan_id);
      if (request !== serial.current) return;
      if (preview.owner_id !== ownerId || preview.source.connection_id !== connectionId ||
          !preview.activation_ready) { setError(t("corpus.scanReviewFailed")); return; }
      upsert({ ...selected, status: "sealed", generation_import_id: preview.import_id });
      onReview(preview);
    } catch (cause) {
      if (request === serial.current) setError(cause instanceof Error ? cause.message : t("corpus.scanReviewFailed"));
    } finally { if (request === serial.current) setBusy(false); }
  };

  return <section className="space-y-2 app-divider-top pt-3" aria-label={t("corpus.scanTitle")}>
    <h4 className="app-title font-semibold">{t("corpus.scanTitle")}</h4>
    <p className="app-help-text">{t("corpus.scanHelp")}</p>
    {error && <StatusMessage tone="error">{error}</StatusMessage>}
    <div className="flex flex-wrap gap-2">
      <AppButton size="sm" disabled={busy || (!pending.current &&
        (selected?.status === "running" || selected?.status === "terminal"))}
        onClick={() => void start()}>{t(pending.current ? "corpus.scanRetryStart" : "corpus.scanStart")}</AppButton>
      <AppButton size="sm" disabled={busy} onClick={() => void load()}>{t("corpus.scanRefreshList")}</AppButton>
    </div>
    {scans.length > 0 && <div className="space-y-1">
      <p className="app-help-text">{t("corpus.scanJobs")}</p>
      {scans.map(scan => <button type="button" key={scan.scan_id} disabled={busy}
        aria-pressed={scan.scan_id === selectedId} title={scan.scan_id}
        className="app-nav-item block w-full text-left px-2 py-1"
        onClick={() => setSelectedId(scan.scan_id)}>
        {new Date(scan.created_at).toLocaleString()} · {t(`corpus.scanStatus.${scan.status}`)}
      </button>)}
    </div>}
    {nextAfter && <AppButton size="sm" disabled={busy} onClick={() => void load(nextAfter)}>
      {t("corpus.scanLoadMore")}</AppButton>}
    {selected && <div className="space-y-2">
      <p>{t("corpus.scanProgress", { count: selected.page_count, status: t(`corpus.scanStatus.${selected.status}`) })}</p>
      {selected.failure_kind && <p className="app-help-text">{t("corpus.scanFailure", { reason: selected.failure_kind })}</p>}
      <div className="flex flex-wrap gap-2">
        <AppButton size="sm" disabled={busy} onClick={() => void update("status")}>{t("corpus.scanRefreshStatus")}</AppButton>
        {selected.status === "running" && <AppButton size="sm" variant="danger" disabled={busy}
          onClick={() => void update("stop")}>{t("corpus.scanStop")}</AppButton>}
        {(selected.status === "failed" || selected.status === "stopped") && <AppButton size="sm" disabled={busy}
          onClick={() => void update("resume")}>{t("corpus.scanResume")}</AppButton>}
        {(selected.status === "terminal" || selected.status === "sealed") && <AppButton size="sm" variant="primary"
          disabled={busy} onClick={() => void review()}>{t("corpus.scanOpenReview")}</AppButton>}
      </div>
    </div>}
  </section>;
}
