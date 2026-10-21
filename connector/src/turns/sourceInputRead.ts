import type { ToolTurnStart } from "../protocol/messages.js";
import type { SourceInputReader, SourceTreePage } from "../tools/sourceInputs/types.js";
import { checkedSourceTreeEntry, sourcePageBytes, sourcePageUnits, sourceTreePageEntries } from "../tools/sourceInputs/types.js";

/** Bounded responses, paired-origin admission, no redirects and turn-only credentials. */
export function httpSourceInputReader(access: NonNullable<ToolTurnStart["source_read"]>, timeoutMilliseconds: number): SourceInputReader {
  const blobSizes = new Map<string, Map<string, number>>();
  async function request(input: string, suffix: string, signal: AbortSignal, maximumBytes: number, units?: readonly string[]): Promise<Buffer> {
    const url = `${access.url}/${encodeURIComponent(input)}${suffix}`;
    const response = await fetch(url, {
      method: units === undefined ? "GET" : "POST", redirect: "error",
      headers: { authorization: `Bearer ${access.token}`, "content-type": "application/json" },
      ...(units === undefined ? {} : { body: JSON.stringify({ units }) }),
      signal: AbortSignal.any([signal, AbortSignal.timeout(timeoutMilliseconds)]),
    });
    if (!response.ok || response.body === null) throw new Error(`Source input read failed (${String(response.status)}).`);
    const chunks: Uint8Array[] = [];
    let bytes = 0;
    const stream = response.body.getReader();
    try {
      for (;;) {
        const reading = await stream.read();
        if (reading.done) break;
        const chunk = reading.value as Uint8Array;
        bytes += chunk.byteLength;
        if (bytes > maximumBytes) throw new Error("Source input response exceeds its byte bound.");
        chunks.push(chunk);
      }
    } finally { await stream.cancel(); stream.releaseLock(); }
    return Buffer.concat(chunks);
  }
  async function json(input: string, suffix: string, signal: AbortSignal, units?: readonly string[]): Promise<unknown> {
    return JSON.parse((await request(input, suffix, signal, sourcePageBytes, units)).toString("utf8")) as unknown;
  }
  return {
    page: async (input, offset, signal) => await json(input, `?offset=${String(offset)}&limit=${String(sourcePageUnits)}`, signal) as Awaited<ReturnType<SourceInputReader["page"]>>,
    texts: async (input, units, signal) => await json(input, "", signal, units) as Awaited<ReturnType<SourceInputReader["texts"]>>,
    tree: async (input, offset, signal) => {
      const result = await json(input, `/tree?offset=${String(offset)}&limit=${String(sourceTreePageEntries)}`, signal);
      if (result === null || typeof result !== "object" || !("entries" in result) || !Array.isArray(result.entries)) throw new Error("Invalid source tree page.");
      const page = result as SourceTreePage;
      if (offset === 0) blobSizes.set(input, new Map());
      const sizes = blobSizes.get(input);
      if (sizes === undefined) throw new Error("Source tree paging must start at zero.");
      for (const raw of page.entries as readonly unknown[]) {
        const hexDigits = raw !== null && typeof raw === "object" && "blob" in raw && typeof raw.blob === "string" && raw.blob.length === 40 ? 40 : 64;
        const entry = checkedSourceTreeEntry(raw, hexDigits);
        const previous = sizes.get(entry.blob);
        if (previous !== undefined && previous !== entry.size) throw new Error("Source tree gives conflicting blob sizes.");
        sizes.set(entry.blob, entry.size);
      }
      return page;
    },
    blob: async (input, blobId, signal) => {
      const size = blobSizes.get(input)?.get(blobId);
      if (size === undefined) throw new Error("Source blob has no listed size.");
      return await request(input, `/blobs/${encodeURIComponent(blobId)}`, signal, size);
    },
  };
}
