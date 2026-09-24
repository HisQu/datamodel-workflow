import React, { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { ModelUseCase, useModelCatalog } from "../../hooks/useModelCatalog";
import { modelOptionKey } from "../../types/modelCatalog";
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
  onGenerate: (selection: { provider: string; model: string }) => Promise<void>;
}

export default function GenerationModelPicker({ api, useCase, selectId, buttonLabel, busy, disabled, onGenerate }: Props) {
  const { t } = useTranslation();
  const catalog = useModelCatalog({ api, useCase, noModelsError: t("threads.noModels"),
    loadFailedError: t("threads.modelsFailed") });
  const reload = catalog.reload;
  useEffect(() => { void reload(); }, [reload]);
  return <div className="threads-generation-picker">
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
        model: catalog.selectedEntry.provider_model_id })}>{buttonLabel}</AppButton>
  </div>;
}
