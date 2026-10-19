import { useTranslation } from "react-i18next";
import { classNames } from "../../ui/styles/classNames";

/** What a connector can do, in plain words; shown before pairing and with the list. */
export default function ConnectorExplanation({ className }: { className?: string }) {
  const { t } = useTranslation();

  return (
    <section className={classNames("app-card-muted space-y-2 p-4 text-sm", className)} aria-labelledby="connector-explanation">
      <h2 id="connector-explanation" className="app-title font-semibold">
        {t("connectors.explanation.title")}
      </h2>
      <ul className="app-text list-disc space-y-1 pl-5">
        <li>{t("connectors.explanation.runsAgents")}</li>
        <li>{t("connectors.explanation.usesSubscriptions")}</li>
        <li>{t("connectors.explanation.keysStay")}</li>
        <li>{t("connectors.explanation.limits")}</li>
        <li>{t("connectors.explanation.revoke")}</li>
      </ul>
    </section>
  );
}
