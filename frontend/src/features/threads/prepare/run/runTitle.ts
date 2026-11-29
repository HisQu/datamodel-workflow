import type { TFunction } from "i18next";
import { formatDocumentVersionRef } from "../../../../shared/references/contentReferences";
import type { ThreadSubject } from "../threadIntent";

/**
 * The generated title of a run (F31: "The title is generated"): the Workflow's name, or "New
 * Thread" without one, then what it works on: one document, its subject segment, or a count of
 * documents. Segments of one document, as a regest with its head (#104), name that document
 * and the subject. The API client fits it to the server's limit.
 */
export function runTitle(workflowName: string | null, entries: readonly ThreadSubject[], t: TFunction): string {
  const name = workflowName ?? t("threads.prepare.run.freeTitle");
  const [subject] = entries;
  if (subject === undefined) {
    return name;
  }
  const documents = new Set(entries.map((entry) => formatDocumentVersionRef(entry.document))).size;
  if (documents > 1) {
    return t("threads.prepare.run.titleOnEntries", { name, count: documents });
  }
  const on = subject.segmentPath === undefined ? subject.label : `${subject.label} #${subject.segmentPath}`;
  return t("threads.prepare.run.titleOnDocument", { name, document: on });
}
