import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readConnectorDownloads } from "../../api/connectorReleasesApi";
import { readConnectorServerAddress } from "../../api/connectorsApi";
import { useLoad } from "../../shared/loading/useLoad";
import ButtonLink from "../../ui/buttons/ButtonLink";
import { browserSystem, connectorPairingLink, downloadFor } from "./connectorLinks";

const SYSTEM_NAMES: Readonly<Record<string, string>> = { windows: "Windows", darwin: "macOS", linux: "Linux" };

function systemName(os: string, arch: string): string {
  return `${SYSTEM_NAMES[os] ?? os}${os === "darwin" ? (arch === "aarch64" ? " (Apple Silicon)" : " (Intel)") : ""}`;
}

/**
 * Getting the connector without a console (F47, O-5): the installer for this browser's system
 * from this server's release channel, then "Connect this PC", which the installed app answers.
 * The SHA-256 is shown beside it (trust on first use, CI-9), and the one warning an unsigned
 * build meets on that system.
 */
export default function GetTheConnector() {
  const { t } = useTranslation();
  const loadDownloads = useCallback((signal: AbortSignal) => readConnectorDownloads(signal), []);
  const loadAddress = useCallback((signal: AbortSignal) => readConnectorServerAddress(signal), []);
  const downloads = useLoad(loadDownloads).state;
  const address = useLoad(loadAddress).state;
  if (downloads.status !== "loaded") return null;
  const { version } = downloads.value;
  const offered = downloads.value.downloads;
  const system = browserSystem(navigator.userAgent);
  const chosen = downloadFor(offered, system);
  const others = offered.filter((download) => download !== chosen);
  const origin = address.status === "loaded" ? address.value : null;

  if (version === null || offered.length === 0) {
    return <p className="app-text-muted text-sm">{t("connectors.download.none")}</p>;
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
          <p className="app-text-muted break-all text-xs">SHA-256 <code className="font-mono">{chosen.sha256}</code></p>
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
      {origin === null ? null : (
        <div className="space-y-1">
          <ButtonLink href={connectorPairingLink(origin)} variant="secondary">{t("connectors.download.connect")}</ButtonLink>
          <p className="app-help-text text-xs">{t("connectors.download.connectHint")}</p>
        </div>
      )}
    </div>
  );
}
