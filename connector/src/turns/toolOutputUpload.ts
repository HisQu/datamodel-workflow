import fs from "node:fs";

import type { ToolTurnStart } from "../protocol/messages.js";
import type { ToolOutputUploader } from "../tools/toolRunTypes.js";

type OutputUpload = NonNullable<ToolTurnStart["output_upload"]>;

/**
 * Uploads a tool's large output to the server (processes.md P-7): `PUT <url>/<output>` with
 * the turn's upload token, the file streamed from disk. The server answers with the
 * SHA-256 and size it stored. The token is used here only; it is never logged. Admission
 * checked that the URL is on the paired origin; a redirect is refused (security review M-5).
 */
export function httpOutputUploader(upload: OutputUpload, timeoutMilliseconds: number): ToolOutputUploader {
  return async (output, file, signal) => {
    const body = await fs.openAsBlob(file);
    const response = await fetch(`${upload.url}/${encodeURIComponent(output)}`, {
      method: "PUT",
      redirect: "error",
      headers: { authorization: `Bearer ${upload.token}`, "content-type": "application/octet-stream" },
      body,
      signal: AbortSignal.any([signal, AbortSignal.timeout(timeoutMilliseconds)]),
    });
    if (!response.ok) throw new Error(`the server answered ${String(response.status)}`);
    const stored = (await response.json()) as { readonly sha256?: unknown; readonly size_bytes?: unknown };
    if (typeof stored.sha256 !== "string" || typeof stored.size_bytes !== "number") throw new Error("the server's answer names no digest");
    return { sha256: stored.sha256, size_bytes: stored.size_bytes };
  };
}
