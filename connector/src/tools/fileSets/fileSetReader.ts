import type { FileContentsPage } from "../../protocol/generated/fileContentsPage.js";
import type { FileSetPage } from "../../protocol/generated/fileSetPage.js";

export type { FileContentsPage, FileSetPage };
export type { FileSetEntry } from "../../protocol/generated/fileSetPage.js";

/** The most entries one listing page holds, and the most files and bytes one contents page holds (the server's bounds). */
export const fileSetPageEntries = 2000;
export const fileContentsPageFiles = 128;
export const fileContentsPageBytes = 4 * 1024 * 1024;

/**
 * Reads a running turn's file sets from its server: supplied by the turn layer, which holds
 * the credential; nothing that reads it ever sees a URL or token. Each answer is checked
 * against the protocol's schema before it is returned, and checked against the turn by the
 * stager after.
 */
/** A file set refused in DMW's words, which a Run may show: its answer or its size is not what the turn names. */
export class FileSetStagingRefused extends Error {}

export interface FileSetReader {
  /** The listing page at `offset`. */
  page(input: string, offset: number, signal: AbortSignal): Promise<FileSetPage>;
  /** As many of `paths` as fit one page, in the order asked, at least one. */
  contents(input: string, paths: readonly string[], signal: AbortSignal): Promise<FileContentsPage>;
  /** One file, larger than a contents page; its bytes, at most `maximumBytes`. */
  content(input: string, path: string, maximumBytes: number, signal: AbortSignal): Promise<Buffer>;
}
