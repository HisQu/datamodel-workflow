import type { ToolTurnStart } from "../protocol/messages.js";
import type { SourceInputReader } from "../tools/sourceInputs/types.js";
import { sourcePageBytes, sourcePageUnits } from "../tools/sourceInputs/types.js";

/** Bounded responses, paired-origin admission, no redirects and turn-only credentials. */
export function httpSourceInputReader(access: NonNullable<ToolTurnStart["source_read"]>, timeoutMilliseconds: number): SourceInputReader {
  async function request(input: string, signal: AbortSignal, offset: number | null, units?: readonly string[]): Promise<unknown> {
    const url = `${access.url}/${encodeURIComponent(input)}${offset === null ? "" : `?offset=${String(offset)}&limit=${String(sourcePageUnits)}`}`;
    const response = await fetch(url, {
      method: offset === null ? "POST" : "GET", redirect: "error",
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
        if (bytes > sourcePageBytes) throw new Error("Source input page exceeds its byte bound.");
        chunks.push(chunk);
      }
    } finally { await stream.cancel(); stream.releaseLock(); }
    return JSON.parse(Buffer.concat(chunks).toString("utf8")) as unknown;
  }
  return {
    page: async (input, offset, signal) => await request(input, signal, offset) as Awaited<ReturnType<SourceInputReader["page"]>>,
    texts: async (input, units, signal) => await request(input, signal, null, units) as Awaited<ReturnType<SourceInputReader["texts"]>>,
  };
}
