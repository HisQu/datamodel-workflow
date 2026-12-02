import { browserApiUrl } from "../http/apiConfiguration";

/**
 * A page a tool rendered (value kind `html_page`, processes.md P-7), which the server keeps with
 * its output entry and serves under its own sandboxing content policy. Route:
 * `server/src/dmw/api/routes/threads/html_pages.py`.
 */
export interface HtmlPageEntry {
  readonly threadId: string;
  /** The `step_output` entry that names the page. */
  readonly entryNumber: number;
}

/** Where the page itself is: opened only from its Run, in a tab of its own. */
export function htmlPageUrl(page: HtmlPageEntry): string {
  return browserApiUrl(`/threads/${encodeURIComponent(page.threadId)}/entries/${String(page.entryNumber)}/html-page`);
}
