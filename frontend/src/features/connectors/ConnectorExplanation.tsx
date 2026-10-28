import { useTranslation } from "react-i18next";
import { classNames } from "../../ui/styles/classNames";

/**
 * What a connector can do, in plain words; shown before pairing. Folded away: the person came
 * to connect a PC, and logins, keys and limits are for whoever asks (TR-A1-05).
 */
export default function ConnectorExplanation({ className }: { className?: string }) {
  const { t } = useTranslation();

  return (
    <details className={classNames("app-card-muted p-4 text-sm", className)}>
      <summary className="app-title cursor-pointer font-semibold">{t("connectors.explanation.title")}</summary>
      <ul className="app-text mt-2 list-disc space-y-1 pl-5">
        <li>{t("connectors.explanation.runsAgents")}</li>
        <li>{t("connectors.explanation.usesSubscriptions")}</li>
        <li>{t("connectors.explanation.keysStay")}</li>
        <li>{t("connectors.explanation.limits")}</li>
        <li>{t("connectors.explanation.revoke")}</li>
      </ul>
    </details>
  );
}
