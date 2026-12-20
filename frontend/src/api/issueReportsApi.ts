import type { ApiSchema } from "./apiSchema";
import { jsonBody, requestJson } from "./http/httpClient";
import { readObject, readString } from "./http/jsonDecoding";

/**
 * "Report a problem" (F13, FR-VERSION-6): an issue on the installation's DMW project, on the
 * DMW version the server runs. Every signed-in person may report; the account administrators
 * read the reports there (W-08). The reporter then adds pictures, each in its own request, so
 * the report is whole before any picture is sent.
 */
export interface IssueReport {
  readonly title: string;
  readonly body: string;
}

/** Resolves to the reported issue's ID. */
export function reportIssue(report: IssueReport): Promise<string> {
  const body: ApiSchema<"ProblemReportBody"> = { title: report.title, body: report.body };
  return requestJson({
    method: "POST",
    path: "/problem-reports",
    body: jsonBody(body),
    decodeResponse: (reported) => readString(readObject(reported, "issue"), "issue_id"),
  });
}

/** Add `picture` to a problem the signed-in person reported; the server owns the rule on type, size and number. */
export function addReportImage(issueId: string, picture: Blob): Promise<void> {
  return requestJson({
    method: "POST",
    path: `/problem-reports/${encodeURIComponent(issueId)}/images`,
    body: { kind: "file", content: picture, contentType: picture.type },
    decodeResponse: () => undefined,
  });
}
