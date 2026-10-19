import { rejectUntilAvailable } from "../errors/uiError";

/**
 * Issues reported to DMW's own issue list (FR-VERSION-6), no longer to GitHub.
 *
 * Arrives in milestone M2. Until then it rejects with `featureUnavailable`.
 */
export interface IssueReport {
  readonly title: string;
  readonly body: string;
}

export function reportIssue(_report: IssueReport): Promise<void> {
  return rejectUntilAvailable("issueReports");
}
