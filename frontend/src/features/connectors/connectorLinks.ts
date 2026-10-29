import type { ConnectorDownload } from "../../api/connectorReleasesApi";

/**
 * "Connect this PC", the one link the DMW Connector app on the person's PC answers (plan CI-4.3):
 * the app asks them to confirm the server and, with the account's ticket (F122), that account;
 * then it pairs (CN-2), at once with the ticket, else approved in the browser. Only before
 * pairing: once a PC is paired, the server asks its connector directly (F85). Without the app,
 * nothing happens.
 */
export function connectorPairingLink(serverOrigin: string, ticket: string | null): string {
  const server = `dmw-connector://pair?server=${encodeURIComponent(serverOrigin)}`;
  return ticket === null ? server : `${server}&ticket=${encodeURIComponent(ticket)}`;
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
