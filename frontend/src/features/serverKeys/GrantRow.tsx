import { useTranslation } from "react-i18next";
import ErrorNotice from "../../errors/ErrorNotice";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import { grantActions } from "./grantRules";
import { moveGrant, type Grant } from "./serverKeysApi";

const CHIP_CLASS = "app-chip inline-flex px-2 py-0.5 text-xs";

/** One grant: who, which kind and state, usage against budget, and whether the host is up. */
export default function GrantRow({ grant, onChanged }: { grant: Grant; onChanged: () => void }) {
  const { t, i18n } = useTranslation();
  const { state, submit } = useSubmission();
  const limit = (value: number | null) => (value === null ? t("serverKeys.noLimit") : value.toLocaleString(i18n.language));

  return (
    <li className="space-y-2 py-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <p className="truncate text-sm font-semibold">{grant.userId === null ? t("serverKeys.pool") : (grant.userName ?? grant.userId)}</p>
          <p className="app-text-muted text-xs">
            {t("serverKeys.usage", {
              period: grant.usage.period,
              calls: grant.usage.usedCalls.toLocaleString(i18n.language),
              callLimit: limit(grant.budgetCalls),
              tokens: grant.usage.usedTokens.toLocaleString(i18n.language),
              tokenLimit: limit(grant.budgetTokens),
            })}
          </p>
          <p className="app-text-muted text-xs">
            {grant.routes === null ? t("serverKeys.allRoutes") : grant.routes.join(", ")}
            {grant.expiresAt !== null ? ` · ${t("serverKeys.expiresAt", { time: formatDateTime(grant.expiresAt, i18n.language) })}` : ""}
          </p>
          <div className="flex gap-2">
            <span className={CHIP_CLASS}>{t(`serverKeys.kinds.${grant.kind}`)}</span>
            <span className={CHIP_CLASS}>{t(`serverKeys.states.${grant.state}`)}</span>
            {grant.state === "active" && grant.userId !== null ? (
              <span className={CHIP_CLASS}>{grant.online ? t("serverKeys.hostOnline") : t("serverKeys.hostOffline")}</span>
            ) : null}
          </div>
        </div>
        <div className="flex shrink-0 gap-2">
          {grantActions(grant).map((action) => (
            <AppButton
              key={action}
              size="sm"
              variant={action === "revoke" ? "danger" : "secondary"}
              disabled={state.status === "submitting"}
              onClick={() => {
                if (action === "revoke" && !window.confirm(t("serverKeys.revokeGrantConfirm"))) return;
                submit(async () => {
                  await moveGrant(grant.grantId, action);
                  onChanged();
                });
              }}
            >
              {t(`serverKeys.actions.${action}`)}
            </AppButton>
          ))}
        </div>
      </div>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </li>
  );
}
