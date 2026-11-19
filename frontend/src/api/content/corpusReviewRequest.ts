import { withinDeadline } from "../http/deadline";
import { requestJson, type JsonRequest } from "../http/httpClient";

/** Full-corpus impact, merge and carry-forward may take several minutes (M3-9-C6). */
export const CORPUS_REVIEW_TIMEOUT_MS = 10 * 60 * 1000;

export function corpusReviewRequest<T>(request: JsonRequest<T>): Promise<T> {
  return withinDeadline(CORPUS_REVIEW_TIMEOUT_MS, request.signal, (signal) => requestJson({ ...request, signal }));
}
