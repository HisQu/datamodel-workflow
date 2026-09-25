import React, { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { ModelUseCase, useModelCatalog } from "../../hooks/useModelCatalog";
import { ModelSelection, modelOptionKey } from "../../types/modelCatalog";
import { listConnections, PersonalConnection } from "../../connections/api";
import { listRunners, PersonalRunner } from "../../connections/runnerApi";
import AppButton from "../ui/AppButton";
import ModelProviderNotice from "../ui/ModelProviderNotice";
import { FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";

interface Props {
  api: ApiClient;
  useCase: ModelUseCase;
  selectId: string;
  buttonLabel: string;
  busy: boolean;
  disabled?: boolean;
  allowPersonal?: boolean;
  ownerId?: string | null;
  onGenerate: (selection: ModelSelection) => Promise<void>;
  onPreview?: (selection: ModelSelection) => Promise<void>;
  onSelectionChange?: () => void;
  previewBusy?: boolean;
  previewDisabled?: boolean;
}

export default function GenerationModelPicker({ api, useCase, selectId, buttonLabel, busy, disabled,
  allowPersonal = false, ownerId = null, onGenerate, onPreview, onSelectionChange, previewBusy, previewDisabled }: Props) {
  const { t } = useTranslation();
  const [connectionId, setConnectionId] = useState(allowPersonal ? "" : "installation");
  const [connections, setConnections] = useState<PersonalConnection[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loadedOwner, setLoadedOwner] = useState<string | null>(null);
  const [connectionsBusy, setConnectionsBusy] = useState(false);
  const [connectionsError, setConnectionsError] = useState(false);
  const [runners, setRunners] = useState<PersonalRunner[]>([]);
  const [runnerCursor, setRunnerCursor] = useState<string | null>(null);
  const [loadedRunnerOwner, setLoadedRunnerOwner] = useState<string | null>(null);
  const [runnersBusy, setRunnersBusy] = useState(false);
  const [runnersError, setRunnersError] = useState(false);
  const ownerRef = useRef(ownerId);
  ownerRef.current = ownerId;
  const listSerial = useRef(0);
  const runnerSerial = useRef(0);
  const localPrefix = "local:";
  const selectedRunner = connectionId.startsWith(localPrefix) && loadedRunnerOwner === ownerId
    ? runners.find(item => item.id === connectionId.slice(localPrefix.length) &&
      item.status === "active" && item.online && item.ready) : null;
  const visibleConnectionId = allowPersonal && selectedRunner ? connectionId :
    allowPersonal && loadedOwner === ownerId &&
    connections.some(item => item.id === connectionId && item.status === "active") ? connectionId :
    allowPersonal ? "" : "installation";
  const localRunner = visibleConnectionId.startsWith(localPrefix) ? selectedRunner : null;
  const catalogConnectionId = localRunner ? localRunner.id : visibleConnectionId;
  const loadConnections = useCallback(async (after?: string) => {
    if (!allowPersonal || !ownerId) return;
    const serial = ++listSerial.current;
    setConnectionsBusy(true); setConnectionsError(false);
    try {
      const page = await listConnections(api, after, "active");
      if (serial !== listSerial.current || ownerRef.current !== ownerId) return;
      setConnections(previous => after ? [...previous, ...page.items] : page.items);
      setNextCursor(page.next_cursor);
      setLoadedOwner(ownerId);
    } catch {
      if (serial === listSerial.current && ownerRef.current === ownerId) {
        setConnectionsError(true);
        setConnectionId(previous => previous.startsWith(localPrefix) ? previous : "");
        setConnections([]);
        setNextCursor(null); setLoadedOwner(null);
      }
    } finally {
      if (serial === listSerial.current && ownerRef.current === ownerId) setConnectionsBusy(false);
    }
  }, [api, allowPersonal, ownerId]);
  const loadRunners = useCallback(async (after?: string) => {
    if (!allowPersonal || !ownerId) return;
    const serial = ++runnerSerial.current;
    setRunnersBusy(true); setRunnersError(false);
    try {
      const page = await listRunners(api, after);
      if (serial !== runnerSerial.current || ownerRef.current !== ownerId) return;
      const received = Array.isArray(page.items) ? page.items : [];
      setRunners(previous => after ? [...previous, ...received] : received);
      setRunnerCursor(page.next_cursor ?? null);
      setLoadedRunnerOwner(ownerId);
    } catch {
      if (serial === runnerSerial.current && ownerRef.current === ownerId) {
        setRunnersError(true);
        setConnectionId(previous => previous.startsWith(localPrefix) ? "" : previous);
        setRunners([]);
        setRunnerCursor(null); setLoadedRunnerOwner(null);
      }
    } finally {
      if (serial === runnerSerial.current && ownerRef.current === ownerId) setRunnersBusy(false);
    }
  }, [api, allowPersonal, ownerId]);
  useEffect(() => {
    listSerial.current += 1;
    runnerSerial.current += 1;
    setConnectionId(allowPersonal ? "" : "installation"); setConnections([]); setNextCursor(null);
    setLoadedOwner(null); setConnectionsError(false);
    setRunners([]); setRunnerCursor(null); setLoadedRunnerOwner(null); setRunnersError(false);
    if (allowPersonal && ownerId) { void loadConnections(); void loadRunners(); }
    return () => { listSerial.current += 1; runnerSerial.current += 1; };
  }, [allowPersonal, loadConnections, loadRunners, ownerId]);
  const catalog = useModelCatalog({ api, useCase, noModelsError: t("threads.noModels"),
    loadFailedError: t("threads.modelsFailed"), connectionId: catalogConnectionId,
    connectionMode: localRunner ? "local" : "api", enabled: !allowPersonal || Boolean(catalogConnectionId),
    ownerId });
  const reload = catalog.reload;
  useEffect(() => { void reload(); }, [reload]);
  return <div className="threads-generation-picker">
    {allowPersonal && <>
      <label className={FORM_LABEL_CLASS} htmlFor={`${selectId}-connection`}>{t("threads.connection")}</label>
      <select id={`${selectId}-connection`} className={FORM_SELECT_CLASS} value={visibleConnectionId}
        disabled={busy} onChange={event => { onSelectionChange?.(); setConnectionId(event.target.value); }}>
        <option value="">{t("threads.chooseConnection")}</option>
        {(loadedOwner === ownerId ? connections : []).map(item => <option key={item.id} value={item.id}>
          {item.label} ({item.provider})</option>)}
        {(loadedRunnerOwner === ownerId ? runners : []).filter(item => item.status === "active" &&
          item.online && item.ready).map(item => <option key={`local-${item.id}`} value={`${localPrefix}${item.id}`}>
          {item.label} ({t("threads.localRunnerConnection")})</option>)}
      </select>
      {nextCursor && <AppButton size="sm" disabled={connectionsBusy || busy}
        onClick={() => void loadConnections(nextCursor)}>{t("threads.loadMoreConnections")}</AppButton>}
      {connectionsError && <p role="alert" className="threads-error">{t("threads.connectionsFailed")}
        <AppButton size="sm" onClick={() => void loadConnections()}>{t("threads.retry")}</AppButton></p>}
      {runnerCursor && <AppButton size="sm" disabled={runnersBusy || busy}
        onClick={() => void loadRunners(runnerCursor)}>{t("threads.loadMoreRunners")}</AppButton>}
      {runnersError && <p role="alert" className="threads-error">{t("threads.runnersFailed")}
        <AppButton size="sm" onClick={() => void loadRunners()}>{t("threads.retry")}</AppButton></p>}
      {loadedOwner === ownerId && loadedRunnerOwner === ownerId && !connections.length &&
        !runners.some(item => item.status === "active" && item.online && item.ready) &&
        <p className="app-text-muted text-sm">{t("threads.addPersonalConnection")}</p>}
      {loadedRunnerOwner === ownerId && runners.some(item => item.status === "active" && !item.ready) &&
        <p className="app-text-muted text-sm">{t("threads.localRunnerUnavailable")}</p>}
    </>}
    <label className={FORM_LABEL_CLASS} htmlFor={selectId}>{t("threads.model")}</label>
    <select id={selectId} className={FORM_SELECT_CLASS} value={catalog.selectedModel}
      onChange={event => { onSelectionChange?.(); catalog.setSelectedModel(event.target.value); }}
      disabled={busy || catalog.loading || (allowPersonal && !catalogConnectionId)}>
      <option value="">{t("threads.chooseModel")}</option>
      {catalog.models.map(model => <option key={modelOptionKey(model)} value={modelOptionKey(model)}>
        {model.display_name} ({model.provider})
      </option>)}
    </select>
    {catalog.error && <p role="alert" className="threads-error">{catalog.error}</p>}
    <ModelProviderNotice providers={catalog.unavailableProviders} />
    {onPreview && <AppButton disabled={busy || previewBusy || previewDisabled || !catalog.selectedEntry}
      onClick={() => catalog.selectedEntry && onPreview({ provider: catalog.selectedEntry.provider,
        model: catalog.selectedEntry.provider_model_id,
        connection_id: catalog.selectedEntry.connection_id,
        ...(localRunner ? { connection_mode: "local" as const } : {}) })}>{t("threads.previewWorkflow")}</AppButton>}
    <AppButton variant="primary" disabled={busy || disabled || !catalog.selectedEntry}
      onClick={() => catalog.selectedEntry && onGenerate({ provider: catalog.selectedEntry.provider,
        model: catalog.selectedEntry.provider_model_id,
        connection_id: catalog.selectedEntry.connection_id,
        ...(localRunner ? { connection_mode: "local" as const } : {}) })}>{buttonLabel}</AppButton>
  </div>;
}
