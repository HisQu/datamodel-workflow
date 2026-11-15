import { createJsonSchemaValidator, type JsonSchemaValidator } from "../jsonSchema/jsonSchemaValidator.js";
import type { ToolRunStart } from "../protocol/messages.js";
import { fileContentsPageSchema } from "../protocol/generated/fileContentsPageSchema.js";
import { fileSetPageSchema } from "../protocol/generated/fileSetPageSchema.js";
import { fileContentsPageBytes, fileContentsPageFiles, FileSetStagingRefused, fileSetPageEntries, type FileContentsPage, type FileSetPage, type FileSetReader } from "../tools/fileSets/fileSetReader.js";

/** A listing page's most bytes: 2000 entries of at most a 1 KiB path and a 4 KiB label each. */
const listingPageBytes = 12 * 1024 * 1024;
/** A contents page's most bytes: 4 MiB of files in base64, with room for their paths. */
const contentsPageBytes = Math.ceil((fileContentsPageBytes * 4) / 3) + fileContentsPageFiles * 2048;

const listingPages = createJsonSchemaValidator<FileSetPage>(fileSetPageSchema, { applyDefaults: false });
const contentsPages = createJsonSchemaValidator<FileContentsPage>(fileContentsPageSchema, { applyDefaults: false });

/**
 * Reads the turn's file sets from its paired server (`file_read`), with the turn's own
 * credential: bounded answers, no redirect (admission checked the URL's origin), a deadline,
 * and every page checked against the protocol's schema. The credential stays here; nothing
 * a tool can read holds it (design I-8).
 */
export function httpFileSetReader(access: NonNullable<ToolRunStart["file_read"]>, timeoutMilliseconds: number): FileSetReader {
  async function request(suffix: string, signal: AbortSignal, maximumBytes: number, body?: unknown): Promise<Buffer> {
    const response = await fetch(`${access.url}/${suffix}`, {
      method: body === undefined ? "GET" : "POST",
      redirect: "error",
      headers: { authorization: `Bearer ${access.token}`, "content-type": "application/json" },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
      signal: AbortSignal.any([signal, AbortSignal.timeout(timeoutMilliseconds)]),
    });
    if (!response.ok || response.body === null) throw new FileSetStagingRefused(`A file set read failed (${String(response.status)}).`);
    const chunks: Uint8Array[] = [];
    let bytes = 0;
    const stream = response.body.getReader();
    try {
      for (;;) {
        const reading = await stream.read();
        if (reading.done) break;
        const chunk = reading.value as Uint8Array;
        bytes += chunk.byteLength;
        if (bytes > maximumBytes) throw new FileSetStagingRefused("A file set answer exceeds its byte bound.");
        chunks.push(chunk);
      }
    } finally {
      await stream.cancel();
      stream.releaseLock();
    }
    return Buffer.concat(chunks);
  }
  function checked<T>(validator: JsonSchemaValidator<T>, data: Buffer): T {
    const result = validator.check(JSON.parse(data.toString("utf8")) as unknown);
    if (!result.valid) throw new FileSetStagingRefused("A file set answer does not match the protocol.");
    return result.value;
  }
  const input = (name: string): string => encodeURIComponent(name);
  return {
    page: async (name, offset, signal) =>
      checked(listingPages, await request(`${input(name)}?offset=${String(offset)}&limit=${String(fileSetPageEntries)}`, signal, listingPageBytes)),
    contents: async (name, paths, signal) =>
      checked(contentsPages, await request(`${input(name)}/contents`, signal, contentsPageBytes, { paths })),
    content: async (name, path, maximumBytes, signal) =>
      await request(`${input(name)}/contents/${path.split("/").map(encodeURIComponent).join("/")}`, signal, maximumBytes),
  };
}
