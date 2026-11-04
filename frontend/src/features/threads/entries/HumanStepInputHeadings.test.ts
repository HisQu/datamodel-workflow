// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it } from "vitest";
import type { HumanStepRequestedPayload } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepInputs } from "./HumanStepEntries";

// Spec: usability round 5, P2-3 (inspector, 4 Nov): "section headings 'Annotation check · #10', 'Annotationen · #6',
// 'Question flags · #84' … bare numbers don't say what they count. #84 can't be a step in an 11-step Run, and '#n'
// already means a statement number in the regest viewer. … the collapsed check doesn't show its result." The
// orchestrator, 15:47: say in words where an input comes from, linked to that entry with the Run's link cue ("aus
// Eintrag 84 ↑"), and show a collapsed check's result in its heading ("bestanden", "2 Befunde").

const CONTEXT = { threadId: "fictional-thread", overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} }, nameOf: () => "Hanna" } as unknown as ThreadContextValue;

function checkResult(status: string, findingCount: number) {
  return { check_id: `fictional-${status}`, kind: "shapes", status, title: null, summary: "Fictional marks checked.", findings: [], finding_count: findingCount, rule_set: null };
}

function request(report: { status: string; results: unknown[] }): HumanStepRequestedPayload {
  return {
    kind: "human_step_requested",
    step_key: "review",
    step: "fictional-review@1",
    instructions: "Review the fictional marks.",
    translations: { de: { input_labels: { annotation_check: "Prüfung der Annotationen" } } },
    inputs: [
      // Two inputs, so the check is folded unless its step reviews it.
      { slot: "annotation_check", from_entry: 10, part: null, text: "", value: { output_kind: "value", value_kind: "check_report", value: { summary: null, ...report }, digest: "fictional" }, label: "Check of the annotations" },
      { slot: "notes", from_entry: 84, part: null, text: "Fictional notes.", value: null, label: "Notes" },
    ],
    response: { kind: "text" },
  } as unknown as HumanStepRequestedPayload;
}

async function headings(language: string, payload: HumanStepRequestedPayload): Promise<HTMLElement[]> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const container = document.createElement("div");
  const root = createRoot(container);
  await i18n.changeLanguage(language);
  await act(async () => { root.render(createElement(MemoryRouter, null, createElement(SourceDocumentContext.Provider, { value: READ_THROUGH }, createElement(ThreadContext.Provider, { value: CONTEXT }, createElement(HumanStepInputs, { payload }))))); await Promise.resolve(); });
  const found = [...container.querySelectorAll("summary")];
  await act(async () => { root.unmount(); await Promise.resolve(); });
  await i18n.changeLanguage("en");
  return found;
}

it.each([
  ["de", "aus Eintrag 10", "aus Eintrag 84"],
  ["en", "from entry 10", "from entry 84"],
])("says in words which entry an input comes from, linked to it with the up cue (%s)", async (language, fromCheck, fromNotes) => {
  const [check, notes] = await headings(language, request({ status: "pass", results: [checkResult("pass", 0)] }));
  for (const [heading, words, entry] of [[check, fromCheck, 10], [notes, fromNotes, 84]] as const) {
    expect(heading?.textContent).not.toContain("#");
    const link = heading?.querySelector("a");
    expect(link?.textContent).toBe(words);
    expect(link?.getAttribute("href")).toBe(appPaths.thread("fictional-thread", entry));
    expect(link?.classList.contains("app-link-cue-up")).toBe(true);
  }
});

// The verdict always shows, and the findings beside it: a passing check may hold warnings (Sol r1 S1).
it.each([
  ["de", { status: "fail", results: [checkResult("fail", 2), checkResult("pass", 0)] }, ["Fehlgeschlagen", "2 Befunde"]],
  ["en", { status: "fail", results: [checkResult("fail", 2), checkResult("pass", 0)] }, ["Fail", "2 findings"]],
  ["de", { status: "fail", results: [checkResult("fail", 1)] }, ["Fehlgeschlagen", "1 Befund"]],
  ["de", { status: "pass", results: [checkResult("pass", 2)] }, ["Bestanden", "2 Befunde"]],
  ["de", { status: "cannot_run", results: [checkResult("cannot_run", 1)] }, ["Nicht ausführbar", "1 Befund"]],
  ["de", { status: "pass", results: [checkResult("pass", 0)] }, ["Bestanden"]],
  ["en", { status: "pass", results: [checkResult("pass", 0)] }, ["Pass"]],
])("a folded check shows its result in its heading (%s, %j)", async (language, report, result) => {
  const [check, notes] = await headings(language, request(report));
  expect(check?.parentElement?.hasAttribute("open")).toBe(false);
  for (const words of result) {
    expect(check?.textContent).toContain(words);
    expect(notes?.textContent).not.toContain(words);
  }
});
