import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { installConnectorUpdate } from "../../../api/connectorsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import DropdownPopover from "../../../ui/overlays/DropdownPopover";
import { ReleaseOffer } from "../GetTheConnector";
import { useFollowPc } from "../pcPage/followPc";
import type { UpdateOffer } from "./connectorUpdate";

interface PcUpdateProps {
  readonly connectorId: string;
  readonly pcName: string;
  readonly offer: UpdateOffer;
  /** Which side the installer panel opens to: the right in the top bar. */
  readonly align?: "left" | "right";
}

/**
 * Update for one PC (F159), on its line and in the top bar (#229): one click, which that PC's
 * tray turns into check, download, signature check and install. The page then follows its PCs
 * (F161), and the line says it is updating, until the connector comes back with the new version
 * and the line goes. When the follow ends first, the button returns: the tray installs only once
 * the PC's turns have ended. A PC without a tray, or with a connector from before it could be
 * asked, gets the release's own installer or command for its system (#226, #232).
 */
export default function PcUpdate({ connectorId, pcName, offer, align = "left" }: PcUpdateProps) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  const { following, follow } = useFollowPc();
  const [asked, setAsked] = useState(false);
  const [needsInstaller, setNeedsInstaller] = useState(false);
  // The follow ended without the new version: Update is offered again (render-time adjustment).
  if (asked && !following) setAsked(false);

  if (offer.through === "installer" || needsInstaller)
    return <GetRelease pcName={pcName} offer={offer} align={align} />;
  if (asked) return <span className="app-text-muted">{t("connectors.list.updating")}</span>;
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
            if (outcome === "sent") {
              follow();
              setAsked(true);
            } else if (outcome === "update_needed") setNeedsInstaller(true);
          });
        }}
      >
        {t("connectors.list.update", { version: offer.version })}
      </AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </>
  );
}

/** "Get 0.1.12": a panel with what to run on that PC; a click outside or Escape closes it. */
function GetRelease({ pcName, offer, align }: { pcName: string; offer: UpdateOffer; align: "left" | "right" }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const anchor = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return undefined;
    const closeOutside = (event: PointerEvent) => {
      if (event.target instanceof Node && anchor.current?.contains(event.target) !== true) setOpen(false);
    };
    document.addEventListener("pointerdown", closeOutside);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
    };
  }, [open]);
  return (
    <div
      ref={anchor}
      className="app-dropdown-anchor"
      onKeyDown={(event) => {
        if (event.key === "Escape") setOpen(false);
      }}
    >
      <AppButton
        type="button"
        variant="primary"
        size="xs"
        aria-expanded={open}
        onClick={() => {
          setOpen((shown) => !shown);
        }}
      >
        {t("connectors.list.getVersion", { version: offer.version })}
      </AppButton>
      {/* A narrow window: the panel spans it below the top bar, wherever the button sits. */}
      <DropdownPopover open={open} align={align} width="lg">
        {/* Its own text colour: in the top bar it would take the bar's light one. */}
        <div className="app-text p-3">
          <ReleaseOffer
            offer={offer.install}
            version={offer.version}
            commandNote={t("connectors.list.updateCommandNote", { pc: pcName })}
            noneText={t("connectors.list.noPackageFor", { pc: pcName, version: offer.version })}
          />
        </div>
      </DropdownPopover>
    </div>
  );
}
