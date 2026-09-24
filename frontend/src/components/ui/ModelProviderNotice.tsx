import React from "react";
import { useTranslation } from "react-i18next";
import StatusMessage from "./StatusMessage";

export default function ModelProviderNotice({ providers }: { providers: string[] }) {
  const { t } = useTranslation();
  return providers.length ? <StatusMessage tone="warning">
    {t("common.modelProvidersUnavailable", { providers: providers.join(", ") })}
  </StatusMessage> : null;
}
