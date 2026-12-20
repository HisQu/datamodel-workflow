import { requestJson } from "../http/httpClient";
import { readArray, readObject, readString } from "../http/jsonDecoding";

/** A competency question connected to a document: its test-data example comes from the document (document-view.md §1). */
export interface DocumentQuestion {
  /** The question's version on `main`, `<item id>@<blob id>`. */
  readonly reference: string;
  readonly question: string;
  /** Where its example comes from: a version of the document, or one of its segments (`…#<segment path>`). */
  readonly source: string;
}

export function listDocumentQuestions(
  projectId: string,
  documentId: string,
  signal?: AbortSignal,
): Promise<DocumentQuestion[]> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/content/documents/${encodeURIComponent(documentId)}/questions`,
    signal,
    decodeResponse: (body) =>
      readArray(readObject(body, "document questions")["items"], "items", (value) => {
        const item = readObject(value, "document question");
        return {
          reference: readString(item, "reference"),
          question: readString(item, "question"),
          source: readString(item, "source"),
        };
      }),
  });
}
