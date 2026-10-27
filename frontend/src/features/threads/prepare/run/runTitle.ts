import type { TFunction } from "i18next";
import type { ThreadSubject } from "../threadIntent";

/** The server's limit on a Thread title. */
export const MAXIMUM_TITLE_LENGTH = 200;

/**
 * The generated title of a run (F31: "The title is generated"): the Workflow's name, or "New
 * Thread" without one, then what it works on: one document, its focused segment, or a count.
 */
export function runTitle(workflowName: string | null, entries: readonly ThreadSubject[], t: TFunction): string {
  const name = workflowName ?? t("threads.prepare.run.freeTitle");
  const [subject] = entries;
  let title: string;
  if (subject === undefined) {
    title = name;
  } else if (entries.length > 1) {
    title = t("threads.prepare.run.titleOnEntries", { name, count: entries.length });
  } else {
    const on = subject.segmentPath === undefined ? subject.label : `${subject.label} #${subject.segmentPath}`;
    title = t("threads.prepare.run.titleOnDocument", { name, document: on });
  }
  return title.slice(0, MAXIMUM_TITLE_LENGTH);
}
