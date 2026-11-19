import { expect, it } from "vitest";
import { ENGLISH, GERMAN, type LocaleTree } from "../../../i18n/localeResources";
import { WORKFLOW_EVENT_KINDS, WORKFLOW_EVENT_VARIANTS, workflowEventKey } from "./workflowEventWords";
import type { WorkflowEventPayload } from "../../../api/threads/liveMessages";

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

// ADR-0047 D3 (the orchestrator, 19 Nov 19:41): a review the outline takes up is deferred, not
// skipped, in its log line as in its state; a skip of any other step still reads skipped.
it("words a skip of a step the Run shows as deferred as deferred, and any other skip as skipped", () => {
  const skip: WorkflowEventPayload = { kind: "workflow_event", event: "skipped", step_key: "review", workflow: null };
  expect(workflowEventKey(skip, false, true)).toBe("deferred");
  expect(workflowEventKey(skip, true, true)).toBe("deferred");
  expect(workflowEventKey(skip, false, false)).toBe("skipped");
  expect(workflowEventKey(skip, true, false)).toBe("skippedOnTheWay");
});
