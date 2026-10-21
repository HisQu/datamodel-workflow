import { useTranslation } from "react-i18next";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { FORM_OPTION_ROW_CLASS } from "../../../ui/styles/formStyles";

interface HostPaysSwitchProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
}

/**
 * The Thread's host pays for other participants' turns on a server key whose provider
 * allows it (ADR-0023, built provisionally, awaiting acceptance). Off, each participant pays
 * for their own turns or the shared pool does. The form shows it only for such a route.
 */
export default function HostPaysSwitch({ checked, onChange }: HostPaysSwitchProps) {
  const { t } = useTranslation();
  return (
    <div className="space-y-2 text-sm">
      <label className={FORM_OPTION_ROW_CLASS}>
        <input type="checkbox" role="switch" checked={checked} onChange={(event) => { onChange(event.target.checked); }} />
        {t("threads.hosting.hostPays.label")}
      </label>
      <p className="app-help-text text-xs">{t("threads.hosting.hostPays.help")}</p>
      {checked ? <StatusMessage tone="warning" title={t("threads.hosting.hostPays.termsTitle")}>{t("threads.hosting.hostPays.terms")}</StatusMessage> : null}
    </div>
  );
}
