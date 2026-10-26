import type { CollectionVersionSummary } from "../../../api/content/contentDecoders";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { messageSubject, shortCommit } from "../../ontology/modelVersions";

/**
 * How the Thread dialogs name a model or corpus version in a list: its tags (such as
 * "Newest"), the subject of its message or else its short commit, and when it was made.
 */
export function versionLabel(version: CollectionVersionSummary, tags: readonly string[], language: string | undefined): string {
  const subject = messageSubject(version.message);
  return [...tags, subject === "" ? shortCommit(version.commit) : subject, formatDateTime(version.committedAt, language)].join(" · ");
}
