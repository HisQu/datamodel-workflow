import { apiUrl } from "../http/apiConfiguration";
import { requestJson, withQuery } from "../http/httpClient";
import { readArray, readInteger, readNullableString, readObject, readString } from "../http/jsonDecoding";

/**
 * The HTML pages tool turns rendered (value kind `html_page`, processes.md P-7), which the
 * server keeps with their output entry. Routes: `server/src/dmw/api/routes/threads/html_pages.py`.
 */

export interface HtmlPage {
  readonly threadId: string;
  /** The `step_output` entry that names the page. */
  readonly entryNumber: number;
  readonly title: string;
  /** The `CollectionVersionRef` of the project content the tool turn read. */
  readonly contentVersion: string;
  readonly workflow: string | null;
  /** ISO 8601. */
  readonly recordedAt: string;
}

/** The project's pages made at `contentVersion`, newest first. */
export function listHtmlPages(projectId: string, contentVersion: string, limit: number, signal?: AbortSignal): Promise<readonly HtmlPage[]> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/html-pages`, { content_version: contentVersion, limit }),
    signal,
    decodeResponse: (value) => readArray(value, "HTML pages", decodeHtmlPage),
  });
}

/** Where the page itself is: only ever the `src` of a sandboxed frame. */
export function htmlPageUrl(page: Pick<HtmlPage, "threadId" | "entryNumber">): string {
  return apiUrl(`/threads/${encodeURIComponent(page.threadId)}/entries/${String(page.entryNumber)}/html-page`);
}

function decodeHtmlPage(value: unknown): HtmlPage {
  const page = readObject(value, "HTML page");
  return {
    threadId: readString(page, "thread_id"),
    entryNumber: readInteger(page, "entry_number"),
    title: readString(page, "title"),
    contentVersion: readString(page, "content_version"),
    workflow: readNullableString(page, "workflow"),
    recordedAt: readString(page, "recorded_at"),
  };
}
