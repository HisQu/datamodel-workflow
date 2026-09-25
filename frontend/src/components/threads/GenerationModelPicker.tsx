import React, { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { ModelUseCase, useModelCatalog } from "../../hooks/useModelCatalog";
import { ModelSelection, modelOptionKey } from "../../types/modelCatalog";
import { listConnections, PersonalConnection } from "../../connections/api";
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
}

export default function GenerationModelPicker({ api, useCase, selectId, buttonLabel, busy, disabled,
  allowPersonal = false, ownerId = null, onGenerate }: Props) {
  const { t } = useTranslation();
  const [connectionId, setConnectionId] = useState("installation");
  const [connections, setConnections] = useState<PersonalConnection[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loadedOwner, setLoadedOwner] = useState<string | null>(null);
  const [connectionsBusy, setConnectionsBusy] = useState(false);
  const [connectionsError, setConnectionsError] = useState(false);
  const ownerRef = useRef(ownerId);
  ownerRef.current = ownerId;
  const listSerial = useRef(0);
  const visibleConnectionId = allowPersonal && loadedOwner === ownerId ? connectionId : "installation";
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
      if (serial === listSerial.current && ownerRef.current === ownerId) setConnectionsError(true);
    } finally {
      if (serial === listSerial.current && ownerRef.current === ownerId) setConnectionsBusy(false);
    }
  }, [api, allowPersonal, ownerId]);
  useEffect(() => {
    listSerial.current += 1;
    setConnectionId("installation"); setConnections([]); setNextCursor(null);
    setLoadedOwner(null); setConnectionsError(false);
    if (allowPersonal && ownerId) void loadConnections();
    return () => { listSerial.current += 1; };
  }, [allowPersonal, loadConnections, ownerId]);
  const catalog = useModelCatalog({ api, useCase, noModelsError: t("threads.noModels"),
    loadFailedError: t("threads.modelsFailed"), connectionId: visibleConnectionId, ownerId });
  const reload = catalog.reload;
  useEffect(() => { void reload(); }, [reload]);
  return <div className="threads-generation-picker">
    {allowPersonal && <>
      <label className={FORM_LABEL_CLASS} htmlFor={`${selectId}-connection`}>{t("threads.connection")}</label>
      <select id={`${selectId}-connection`} className={FORM_SELECT_CLASS} value={visibleConnectionId}
        disabled={busy} onChange={event => setConnectionId(event.target.value)}>
        <option value="installation">{t("threads.installationConnection")}</option>
        {(loadedOwner === ownerId ? connections : []).map(item => <option key={item.id} value={item.id}>
          {item.label} ({item.provider})</option>)}
      </select>
      {nextCursor && <AppButton size="sm" disabled={connectionsBusy || busy}
        onClick={() => void loadConnections(nextCursor)}>{t("threads.loadMoreConnections")}</AppButton>}
      {connectionsError && <p role="alert" className="threads-error">{t("threads.connectionsFailed")}
        <AppButton size="sm" onClick={() => void loadConnections(nextCursor ?? undefined)}>{t("threads.retry")}</AppButton></p>}
    </>}
    <label className={FORM_LABEL_CLASS} htmlFor={selectId}>{t("threads.model")}</label>
    <select id={selectId} className={FORM_SELECT_CLASS} value={catalog.selectedModel}
      onChange={event => catalog.setSelectedModel(event.target.value)} disabled={busy || catalog.loading}>
      <option value="">{t("threads.chooseModel")}</option>
      {catalog.models.map(model => <option key={modelOptionKey(model)} value={modelOptionKey(model)}>
        {model.display_name} ({model.provider})
      </option>)}
    </select>
    {catalog.error && <p role="alert" className="threads-error">{catalog.error}</p>}
    <ModelProviderNotice providers={catalog.unavailableProviders} />
    <AppButton variant="primary" disabled={busy || disabled || !catalog.selectedEntry}
      onClick={() => catalog.selectedEntry && onGenerate({ provider: catalog.selectedEntry.provider,
        model: catalog.selectedEntry.provider_model_id,
        connection_id: catalog.selectedEntry.connection_id })}>{buttonLabel}</AppButton>
  </div>;
}
