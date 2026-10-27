import type { ConnectorDownload } from "../../api/connectorReleasesApi";

/**
 * Links the DMW Connector app on the person's PC answers (plan CI-4.3, CI-4.8). Whichever PC's
 * browser opens one, that PC's connector answers, so a link never has to guess which PC the
 * browser is on. Without the app installed, the browser does nothing with them.
 */
export function connectorPageLink(section: "agents" | "approvals"): string {
  return `dmw-connector://${section}`;
}

/** "Connect this PC": the app asks the person to confirm the server, then pairs (CN-2). */
export function connectorPairingLink(serverOrigin: string): string {
  return `dmw-connector://pair?server=${encodeURIComponent(serverOrigin)}`;
}

/** The system the browser runs on, as the release job names systems; `null` when it can't tell. */
export function browserSystem(userAgent: string): string | null {
  if (/Windows/i.test(userAgent)) return "windows";
  if (/Mac OS X|Macintosh/i.test(userAgent)) return "darwin";
  if (/Linux|X11/i.test(userAgent) && !/Android/i.test(userAgent)) return "linux";
  return null;
}

/**
 * The installer to offer first: the one for this browser's system. Apple Silicon Macs report
 * an Intel user agent, so on a Mac the Apple Silicon build comes first.
 */
export function downloadFor(downloads: readonly ConnectorDownload[], system: string | null): ConnectorDownload | null {
  const forSystem = downloads.filter((download) => download.os === system);
  return forSystem.find((download) => download.arch === (system === "darwin" ? "aarch64" : "x86_64")) ?? forSystem[0] ?? null;
}
