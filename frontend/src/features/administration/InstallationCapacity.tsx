import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readInstallationCapacity } from "../../api/settingsApi";
import { formatBytes, formatNumber } from "../../shared/formatting/numbers";
import { useLoad } from "../../shared/loading/useLoad";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";

/**
 * The installation's two fail-safes as they stand now: accounts against their limit, and the
 * server's free disk space against the floor its configuration file keeps. Either one reached
 * stops new sign-ups; a low disk also stops members' new projects, uploads and imports. The page
 * keys it by the settings in force, so it is read again after a change.
 */
export default function InstallationCapacity() {
  const { t, i18n } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readInstallationCapacity(signal), []);
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  const capacity = state.value;
  const accounts = formatNumber(capacity.accounts, i18n.language);
  return (
    <div className="space-y-2 text-sm">
      <p>
        {capacity.accountLimit === null
          ? t("administration.installation.capacity.accountsUnlimited", { accounts })
          : t("administration.installation.capacity.accounts", {
              accounts,
              limit: formatNumber(capacity.accountLimit, i18n.language),
            })}
      </p>
      <p>
        {t("administration.installation.capacity.disk", {
          free: formatBytes(capacity.freeDiskBytes, i18n.language),
          floor: formatBytes(capacity.minimumFreeDiskBytes, i18n.language),
        })}
      </p>
      {capacity.registrationClosedBecause === null ? null : (
        <StatusMessage tone="warning">
          {t(`administration.installation.capacity.closed.${capacity.registrationClosedBecause}`)}
        </StatusMessage>
      )}
    </div>
  );
}
