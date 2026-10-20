import { useTranslation } from "react-i18next";
import type { JsonObject } from "../../api/http/jsonDecoding";
import { itemLifecycle } from "./itemLifecycle";

/** The lifecycle state of a process item: a chip, and for deprecated and retired items
 * what that means, why, and what replaces it. */
export default function ItemLifecycleBadge({ definition }: { definition: JsonObject | null }) {
  const { t } = useTranslation();
  const lifecycle = itemLifecycle(definition);
  if (lifecycle === null) {
    return null;
  }
  const ended = lifecycle.state === "deprecated" || lifecycle.state === "retired";
  return (
    <div className="space-y-0.5 text-xs" data-lifecycle={lifecycle.state}>
      <p className={`app-chip inline-block px-1.5 py-0.5 ${ended ? "font-semibold" : ""}`}>{t(`reviews.lifecycle.state.${lifecycle.state}`)}</p>
      {ended ? <p className="app-text-muted">{t(`reviews.lifecycle.${lifecycle.state === "retired" ? "retiredNote" : "deprecatedNote"}`)}</p> : null}
      {lifecycle.reason !== null ? <p className="app-text-muted">{t("reviews.lifecycle.reason", { reason: lifecycle.reason })}</p> : null}
      {lifecycle.replacedBy === "none" ? <p className="app-text-muted">{t("reviews.lifecycle.noReplacement")}</p> : null}
      {lifecycle.replacedBy !== null && lifecycle.replacedBy !== "none" ? (
        <p className="app-text-muted font-mono">{t("reviews.lifecycle.replacedBy", { itemId: lifecycle.replacedBy })}</p>
      ) : null}
    </div>
  );
}
