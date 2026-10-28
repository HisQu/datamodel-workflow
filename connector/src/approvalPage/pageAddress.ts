import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

import { readJsonFile, writeJsonFileAtomically } from "../storage/atomicJsonFile.js";

const addressFileName = "approval-page.json";

/** Where the running connector serves its page, for `tools page`; never a secret. */
export interface ApprovalPageAddress {
  readonly format: "dmw-approval-page/1";
  readonly url: string;
  readonly pid: number;
}

export function writePageAddress(serverDirectory: string, url: string): void {
  writeJsonFileAtomically(path.join(serverDirectory, addressFileName), { format: "dmw-approval-page/1", url, pid: process.pid } satisfies ApprovalPageAddress);
}

export function removePageAddress(serverDirectory: string): void {
  fs.rmSync(path.join(serverDirectory, addressFileName), { force: true });
}

/** The page of a connector that is still running; `null` if none. */
export function readPageAddress(serverDirectory: string): ApprovalPageAddress | null {
  const address = readJsonFile(path.join(serverDirectory, addressFileName)) as ApprovalPageAddress | undefined;
  if (address?.format !== "dmw-approval-page/1") return null;
  try {
    process.kill(address.pid, 0);
    return address;
  } catch {
    return null;
  }
}

/** How long a browser's launcher has to fail before it counts as started. */
const launcherFailureMilliseconds = 1000;

/** What decides how a link opens: the browser `BROWSER` names, and whether a display server runs. */
export interface BrowserSurroundings {
  readonly browser: string | undefined;
  readonly display: boolean;
}

function browserSurroundings(): BrowserSurroundings {
  return { browser: process.env["BROWSER"], display: Boolean(process.env["DISPLAY"] || process.env["WAYLAND_DISPLAY"]) };
}

/**
 * Opens a URL in the owner's browser, without a shell parsing it: the one `BROWSER` names, as
 * Vite and xdg-open read it (a `.js` script runs with this Node.js), else the system's default.
 * Resolves `true` once the browser's program started and didn't fail at once, `false` when the PC
 * has no desktop to open it on, or the program can't start or exits with an error at once.
 */
export function openInBrowser(url: string, surroundings: BrowserSurroundings = browserSurroundings(), platform: NodeJS.Platform = process.platform): Promise<boolean> {
  const chosen = surroundings.browser;
  const [command, args]: [string, string[]] =
    chosen !== undefined && chosen !== "" ? (/\.[cm]?js$/i.test(chosen) ? [process.execPath, [chosen, url]] : [chosen, [url]])
    : platform === "win32" ? ["rundll32.exe", ["url.dll,FileProtocolHandler", url]]
    : platform === "darwin" ? ["open", [url]]
    : ["xdg-open", [url]];
  // Without a display server, xdg-open has nowhere to open a browser (a server or SSH session).
  if (command === "xdg-open" && !surroundings.display) return Promise.resolve(false);
  return new Promise((resolve) => {
    try {
      const child = spawn(command, args, { detached: true, stdio: "ignore", windowsHide: true });
      child.once("error", () => { resolve(false); });
      // A launcher that fails (xdg-open without a browser, a missing script) exits at once with an
      // error code; one that hands over exits 0, and a browser started directly keeps running.
      child.once("exit", (code) => { resolve(code === 0); });
      setTimeout(() => { resolve(true); }, launcherFailureMilliseconds).unref();
      child.unref();
    } catch {
      resolve(false);
    }
  });
}
