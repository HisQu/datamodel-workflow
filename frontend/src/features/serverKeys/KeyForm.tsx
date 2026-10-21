import { useState } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import {
  FORM_CARD_TIGHT_CLASS,
  FORM_CONTROL_CLASS,
  FORM_HELP_TEXT_CLASS,
  FORM_LABEL_CLASS,
  FORM_OPTION_ROW_CLASS,
  FORM_SELECT_CLASS,
} from "../../ui/styles/formStyles";
import { API_KINDS, addServerKey, type ApiKind } from "./serverKeysApi";

/**
 * Add a server key. The key field is write-only: the form clears it once sent, and the
 * server stores it only if the provider lists models with it.
 */
export default function KeyForm({ onAdded }: { onAdded: () => void }) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  const [routeId, setRouteId] = useState("");
  const [api, setApi] = useState<ApiKind>("openai");
  const [baseUrl, setBaseUrl] = useState("");
  const [trialAllowed, setTrialAllowed] = useState(false);
  const [hostPaysAllowed, setHostPaysAllowed] = useState(false);
  const [apiKey, setApiKey] = useState("");
  const compatible = api === "openai_compatible";

  return (
    <form
      className={FORM_CARD_TIGHT_CLASS}
      autoComplete="off"
      onSubmit={(event) => {
        event.preventDefault();
        const sent = apiKey;
        setApiKey("");
        submit(async () => {
          await addServerKey({ routeId, api, baseUrl: compatible ? baseUrl : null, trialAllowed, hostPaysAllowed, apiKey: sent });
          setRouteId("");
          onAdded();
        });
      }}
    >
      <p className="text-sm font-semibold">{t("serverKeys.addKey")}</p>
      <label className={FORM_LABEL_CLASS}>
        {t("serverKeys.routeName")}
        <input className={FORM_CONTROL_CLASS} required pattern="[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}" value={routeId} onChange={(event) => { setRouteId(event.target.value); }} />
      </label>
      <label className={FORM_LABEL_CLASS}>
        {t("serverKeys.provider")}
        <select className={FORM_SELECT_CLASS} value={api} onChange={(event) => { setApi(event.target.value as ApiKind); }}>
          {API_KINDS.map((kind) => (
            <option key={kind} value={kind}>
              {t(`serverKeys.api.${kind}`)}
            </option>
          ))}
        </select>
      </label>
      {api === "gemini" ? <p className={FORM_HELP_TEXT_CLASS}>{t("serverKeys.geminiBilledOnly")}</p> : null}
      {compatible ? (
        <label className={FORM_LABEL_CLASS}>
          {t("serverKeys.baseUrl")}
          <input className={FORM_CONTROL_CLASS} type="url" required value={baseUrl} onChange={(event) => { setBaseUrl(event.target.value); }} />
        </label>
      ) : null}
      <label className={FORM_LABEL_CLASS}>
        {t("serverKeys.apiKey")}
        <input className={FORM_CONTROL_CLASS} type="password" required minLength={8} autoComplete="new-password" value={apiKey} onChange={(event) => { setApiKey(event.target.value); }} />
      </label>
      <label className={FORM_OPTION_ROW_CLASS}>
        <input type="checkbox" checked={trialAllowed} onChange={(event) => { setTrialAllowed(event.target.checked); }} />
        {t("serverKeys.allowTrials")}
      </label>
      <label className={FORM_OPTION_ROW_CLASS}>
        <input type="checkbox" checked={hostPaysAllowed} onChange={(event) => { setHostPaysAllowed(event.target.checked); }} />
        {t("serverKeys.allowHostPays")}
      </label>
      {hostPaysAllowed ? <p className={FORM_HELP_TEXT_CLASS}>{t("serverKeys.hostPaysHelp")}</p> : null}
      <p className={FORM_HELP_TEXT_CLASS}>{t("serverKeys.keyHelp")}</p>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <AppButton type="submit" size="sm" variant="primary" disabled={state.status === "submitting"}>
        {t("serverKeys.addKey")}
      </AppButton>
    </form>
  );
}
