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

/**
 * Opens a URL in the owner's default browser, without a shell parsing it. Failure is
 * quiet: the link is printed as well.
 */
export function openInBrowser(url: string): void {
  const [command, args] =
    process.platform === "win32" ? ["rundll32.exe", ["url.dll,FileProtocolHandler", url]]
    : process.platform === "darwin" ? ["open", [url]]
    : ["xdg-open", [url]];
  try {
    const child = spawn(command, args, { detached: true, stdio: "ignore", windowsHide: true });
    child.on("error", () => undefined);
    child.unref();
  } catch {
    // The link is printed in the connector's window.
  }
}
