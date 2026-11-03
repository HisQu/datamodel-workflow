import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { installConnectorUpdate } from "../../../api/connectorsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { appPaths } from "../../../shared/routing/appPaths";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import { WAITING_POLL_MILLISECONDS, useRefreshWhile } from "../setup/useConnectorSetup";
import type { UpdateOffer } from "./connectorUpdate";

/**
 * How long the line says "Updating…" before it offers Update again: the tray installs once the
 * PC's turns have ended, then the connector comes back with the new version and the line goes.
 */
const UPDATE_WAIT_MILLISECONDS = 10 * 60_000;

interface PcUpdateProps {
  readonly connectorId: string;
  readonly offer: UpdateOffer;
  /** Reads the PC list again, quietly, while the PC updates. */
  readonly onRefresh: () => void;
}

/**
 * Update for one PC (F159): one click, which that PC's tray turns into check, download,
 * signature check and install. A PC without a tray, or with a connector from before it could
 * be asked, gets the release's installer instead.
 */
export default function PcUpdate({ connectorId, offer, onRefresh }: PcUpdateProps) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  const [updating, setUpdating] = useState(false);
  const [needsInstaller, setNeedsInstaller] = useState(false);
  useRefreshWhile(updating, WAITING_POLL_MILLISECONDS, onRefresh);
  useEffect(() => {
    if (!updating) return undefined;
    const timer = window.setTimeout(() => { setUpdating(false); }, UPDATE_WAIT_MILLISECONDS);
    return () => { window.clearTimeout(timer); };
  }, [updating]);

  if (offer.through === "installer" || needsInstaller) {
    return (
      <ButtonLink to={appPaths.connectorSetup()} variant="primary" size="xs">
        {t("connectors.list.getVersion", { version: offer.version })}
      </ButtonLink>
    );
  }
  if (updating) return <span className="app-text-muted">{t("connectors.list.updating")}</span>;
  return (
    <>
      <AppButton
        type="button"
        variant="primary"
        size="xs"
        disabled={state.status === "submitting"}
        onClick={() => {
          submit(async () => {
            const outcome = await installConnectorUpdate(connectorId);
            if (outcome === "sent") setUpdating(true);
            else if (outcome === "update_needed") setNeedsInstaller(true);
          });
        }}
      >
        {t("connectors.list.update", { version: offer.version })}
      </AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </>
  );
}
