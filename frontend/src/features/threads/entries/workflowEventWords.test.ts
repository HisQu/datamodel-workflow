import { expect, it } from "vitest";
import { ENGLISH, GERMAN, type LocaleTree } from "../../../i18n/localeResources";
import { WORKFLOW_EVENT_KINDS, WORKFLOW_EVENT_VARIANTS } from "./workflowEventWords";

// Terra TR-B1b-05: the log showed the raw key `threads.events.workflow.run_to`. Every event kind
// the server records, and every variant of one, has its words in English and in German.

function wordsAt(tree: LocaleTree, path: readonly string[]): unknown {
  return path.reduce<unknown>((node, key) => (typeof node === "object" && node !== null ? (node as LocaleTree)[key] : undefined), tree);
}

it("words every Workflow event in the log, in English and German", () => {
  const keys = [...WORKFLOW_EVENT_KINDS, ...WORKFLOW_EVENT_VARIANTS];
  for (const [language, tree] of [["en", ENGLISH], ["de", GERMAN]] as const) {
    const missing = keys.filter((key) => typeof wordsAt(tree, ["threads", "events", "workflow", key]) !== "string");
    expect({ language, missing }).toEqual({ language, missing: [] });
  }
});
