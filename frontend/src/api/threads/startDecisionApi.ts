import { ACCESS_REFUSALS, readDecision, type AccessRefusal, type Decision } from "../access/decisions";
import { jsonBody, requestJson } from "../http/httpClient";
import { readObject } from "../http/jsonDecoding";
import type { ThreadBindings } from "./liveMessages";

/** What a start binds that works on the project content alone: that version, and no corpus or document, as a
 * release starts, or a Run's entry asks before its preparation chooses more. Pure. */
export function contentBindings(contentVersion: string): ThreadBindings {
  return { content_version: contentVersion, corpus_version: null, subject: null };
}

/**
 * Whether the caller may start a Run of `workflow` on these bindings, as the start route decides:
 * allowed, or refused for the first permission the start or the Workflow's steps need that they
 * lack, such as releasing, with what would open it (Johannes, 17 Nov 09:07). Writes nothing.
 */
export function readStartDecision(
  projectId: string,
  workflow: string,
  bindings: ThreadBindings,
  signal?: AbortSignal,
): Promise<Decision<AccessRefusal>> {
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}/threads/start-decision`,
    body: jsonBody({ workflow, bindings }),
    signal,
    decodeResponse: (body) => readDecision(readObject(body, "start decision"), ACCESS_REFUSALS, projectId),
  });
}
