import type { ConnectorDownloads } from "../../../api/connectorReleasesApi";
import type { ListedConnector } from "../../../api/connectorsApi";
import { offerFor, releasePlatformOf, type SystemOffer } from "../connectorLinks";

/**
 * What a PC's line offers when the server offers a newer connector release than the one that
 * runs there (F159): Update, which that PC's tray installs in one go, or, for a PC without a
 * tray (Linux, `updates/1` absent), the release's own installer or command for that PC's
 * system and CPU, never this browser's (#226, #232), or none where the release has nothing for it.
 */
export interface UpdateOffer {
  readonly version: string;
  readonly through: "tray" | "installer";
  /** What to run on that PC to get this release; also the tray's fallback. */
  readonly install: SystemOffer;
}

/** `null` when nothing is newer, the PC is not connected, or its version is not known yet. */
export function updateOffer(connector: ListedConnector, offered: ConnectorDownloads | null): UpdateOffer | null {
  const running = connector.status.runningVersion;
  const version = offered?.version ?? null;
  if (offered === null || version === null || running === null || !connector.status.online || connector.hostedByServer)
    return null;
  if (!isOlderRelease(running, version)) return null;
  const { platformOs, platformArch } = connector.device;
  const { system, arch } = releasePlatformOf(platformOs, platformArch);
  return { version, through: platformOs === "linux" ? "installer" : "tray", install: offerFor(offered, system, arch) };
}

/**
 * The connector version a PC last reported, the one that runs there; the version it named at
 * pairing until its first report. The device record keeps what the PC said when it was paired.
 */
export function reportedVersion({ device, status }: Pick<ListedConnector, "device" | "status">): string {
  return status.runningVersion ?? device.connectorVersion;
}

const RELEASE_VERSION = /^(\d+)\.(\d+)\.(\d+)$/;

/** Whether release `running` comes before release `offered` (both major.minor.patch); `false` for anything else. */
export function isOlderRelease(running: string, offered: string): boolean {
  const a = RELEASE_VERSION.exec(running);
  const b = RELEASE_VERSION.exec(offered);
  if (a === null || b === null) return false;
  for (let part = 1; part <= 3; part += 1) {
    const difference = Number(a[part]) - Number(b[part]);
    if (difference !== 0) return difference < 0;
  }
  return false;
}
