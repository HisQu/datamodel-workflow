import type { UiError } from "../../errors/uiError";

/** How many characters of a commit ID name a model version in lists. */
const SHORT_COMMIT_LENGTH = 8;

export function shortCommit(commit: string): string {
  return commit.slice(0, SHORT_COMMIT_LENGTH);
}

/** The first line of a commit message: its subject, without trailers such as the change set. */
export function messageSubject(message: string): string {
  return message.split("\n", 1)[0]?.trim() ?? message;
}

/** A project gets its content with its first change set; before that it has no version. */
export function hasNoContentYet(error: UiError): boolean {
  return (
    error.kind === "problem" &&
    error.problem.code === "resource_not_found" &&
    error.problem.details["resource_kind"] === "project_content"
  );
}
