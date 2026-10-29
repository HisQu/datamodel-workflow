import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { readConnectorDownloads } from "../../api/connectorReleasesApi";
import { issuePairingTicket, readConnectorServerAddress } from "../../api/connectorsApi";
import { useSession } from "../../session/sessionContext";
import { useLoad } from "../../shared/loading/useLoad";
import LoadStatus from "../../ui/feedback/LoadStatus";
import AppButton from "../../ui/buttons/AppButton";
import ButtonLink from "../../ui/buttons/ButtonLink";
import { browserSystem, connectorPairingLink, downloadFor } from "./connectorLinks";
import { writePairingTicketId } from "./thisPc/thisPc";

const SYSTEM_NAMES: Readonly<Record<string, string>> = { windows: "Windows", darwin: "macOS", linux: "Linux" };

function systemName(os: string, arch: string): string {
  return `${SYSTEM_NAMES[os] ?? os}${os === "darwin" ? (arch === "aarch64" ? " (Apple Silicon)" : " (Intel)") : ""}`;
}

/** How long "Open DMW Connector" waits for the app to take the focus before it offers the other ways. */
const APP_LINK_WAIT_MILLISECONDS = 2_000;

/**
 * Getting the connector without a console (F47, O-5): the installer for this browser's system
 * from this server's release channel (`threads.connector_hub.release_folder`, its links on the
 * server's public address). Its SHA-256 waits behind Details (trust on first use, CI-9; P-I), and the
 * one warning an unsigned build meets on that system. Without a release, it says so in one line
 * with the next step, the administrator's (D-03, TR-A1-01); a list that couldn't be read says
 * that, never an empty step.
 */
export default function GetTheConnector() {
  const { t } = useTranslation();
  const { session } = useSession();
  const loadDownloads = useCallback((signal: AbortSignal) => readConnectorDownloads(signal), []);
  const { state: downloads, reload } = useLoad(loadDownloads);
  if (downloads.status !== "loaded") return <LoadStatus state={downloads} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  const { version } = downloads.value;
  const offered = downloads.value.downloads;
  const system = browserSystem(navigator.userAgent);
  const chosen = downloadFor(offered, system);
  const others = offered.filter((download) => download !== chosen);

  if (version === null || offered.length === 0) {
    const isAdministrator = session.status === "signedIn" && session.session.account.accountRole === "administrator";
    return (
      <p className="app-text text-sm">
        {t("connectors.download.none")} {t(isAdministrator ? "connectors.download.noneAdministrator" : "connectors.download.noneMember")}
      </p>
    );
  }
  return (
    <div className="space-y-3">
      {chosen === null ? (
        <p className="app-text text-sm">{t("connectors.download.noneForSystem")}</p>
      ) : (
        <div className="space-y-1">
          <ButtonLink href={chosen.url} download={chosen.file} variant="primary">
            {t("connectors.download.button", { system: systemName(chosen.os, chosen.arch), version, size: Math.max(1, Math.round(chosen.size / 1e6)) })}
          </ButtonLink>
          <p className="app-help-text text-xs">{t(chosen.os === "darwin" ? "connectors.download.macNote" : chosen.os === "windows" ? "connectors.download.windowsNote" : "connectors.download.linuxNote")}</p>
          <details className="app-text-muted text-xs">
            <summary className="cursor-pointer">{t("connectors.list.details")}</summary>
            <p className="mt-1 break-all">SHA-256 <code className="font-mono">{chosen.sha256}</code></p>
          </details>
        </div>
      )}
      {others.length === 0 ? null : (
        <p className="app-text-muted text-xs">
          {t("connectors.download.otherSystems")}{" "}
          {others.map((download, index) => (
            <span key={download.file}>
              {index > 0 ? ", " : ""}
              <a className="app-link" href={download.url} download={download.file}>{systemName(download.os, download.arch)}</a>
            </span>
          ))}
        </p>
      )}
    </div>
  );
}

/**
 * Before pairing, no connection to the PC exists to ask through (F85), so "Open DMW Connector"
 * tries the app's link, with a new ticket of this account in it (F122): the app shows the
 * server and this account, and once the person connects there, the PC pairs without another
 * approval here. Without a ticket, such as when making one failed, the link still pairs, with
 * the approval in the browser. Whether an app answered can't be known; a page that keeps the
 * focus for two seconds only adds the other ways, as Zoom, Slack and Teams do. It never claims
 * the app is there. Without a server address to pair with, there is nothing to offer.
 */
export function ConnectThisPc() {
  const loadAddress = useCallback((signal: AbortSignal) => readConnectorServerAddress(signal), []);
  const address = useLoad(loadAddress).state;
  return address.status === "loaded" && address.value !== null ? <ConnectThisPcButton origin={address.value} /> : null;
}

function ConnectThisPcButton({ origin }: { origin: string }) {
  const { t } = useTranslation();
  const { session } = useSession();
  const userId = session.status === "signedIn" ? session.session.account.userId : null;
  const [nothingOpened, setNothingOpened] = useState(false);
  const [making, setMaking] = useState(false);
  const waiting = useRef<number | null>(null);
  useEffect(() => () => {
    if (waiting.current !== null) window.clearTimeout(waiting.current);
  }, []);
  const tryApp = async () => {
    setNothingOpened(false);
    setMaking(true);
    // The click's own activation still lets the browser open the app after this short request.
    const issued = await issuePairingTicket().catch(() => null);
    setMaking(false);
    if (issued !== null && userId !== null) writePairingTicketId(userId, issued.ticketId);
    let left = false;
    const leave = () => { left = true; };
    window.addEventListener("blur", leave, { once: true });
    window.location.assign(connectorPairingLink(origin, issued?.ticket ?? null));
    if (waiting.current !== null) window.clearTimeout(waiting.current);
    waiting.current = window.setTimeout(() => {
      window.removeEventListener("blur", leave);
      setNothingOpened(!left && !document.hidden);
    }, APP_LINK_WAIT_MILLISECONDS);
  };
  return (
    <>
      <AppButton type="button" variant="secondary" size="sm" disabled={making} onClick={() => { void tryApp(); }}>{t("connectors.download.connect")}</AppButton>
      {nothingOpened ? <p role="status" className="app-help-text text-xs">{t("connectors.download.nothingOpened")}</p> : null}
    </>
  );
}
