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

async function headings(language: string, payload: HumanStepRequestedPayload): Promise<HTMLElement[]> {
  return (await rendered(language, payload)).summaries;
}

// Spec: usability round 5, P2-3 (inspector, 4 Nov): "section headings 'Annotation check · #10', 'Annotationen · #6',
// 'Question flags · #84' … bare numbers don't say what they count. #84 can't be a step in an 11-step Run, and '#n'
// already means a statement number in the regest viewer. … the collapsed check doesn't show its result." The
// orchestrator, 15:47: say in words where an input comes from, linked to that entry with the Run's link cue ("aus
// Eintrag 84 ↑"), and show a collapsed check's result in its heading ("bestanden", "2 Befunde").

const CONTEXT = {
  threadId: "fictional-thread",
  overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} },
  nameOf: () => "Hanna",
} as unknown as ThreadContextValue;

function checkResult(status: string, findingCount: number) {
  return {
    check_id: `fictional-${status}`,
    kind: "shapes",
    status,
    title: null,
    summary: "Fictional marks checked.",
    findings: [],
    finding_count: findingCount,
    rule_set: null,
  };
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
      {
        slot: "annotation_check",
        from_entry: 10,
        part: null,
        text: "",
        value: {
          output_kind: "value",
          value_kind: "check_report",
          value: { summary: null, ...report },
          digest: "fictional",
        },
        label: "Check of the annotations",
      },
      { slot: "notes", from_entry: 84, part: null, text: "Fictional notes.", value: null, label: "Notes" },
    ],
    response: { kind: "text" },
  } as unknown as HumanStepRequestedPayload;
}

interface Rendered {
  readonly summaries: HTMLElement[];
  readonly links: HTMLAnchorElement[];
  /** The focusable controls in document order, which is Tab's order where none sets a tabindex, by tag and text; a
   * folded input's content takes no focus. The browser's own Tab and Enter are walked headless (keyboard-walk). */
  readonly tabOrder: string[][];
}

async function rendered(language: string, payload: HumanStepRequestedPayload): Promise<Rendered> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const container = document.createElement("div");
  const root = createRoot(container);
  await i18n.changeLanguage(language);
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(
          SourceDocumentContext.Provider,
          { value: READ_THROUGH },
          createElement(ThreadContext.Provider, { value: CONTEXT }, createElement(HumanStepInputs, { payload })),
        ),
      ),
    );
    await Promise.resolve();
  });
  const controls = [...container.querySelectorAll<HTMLElement>("summary, a[href], button")];
  const found: Rendered = {
    summaries: [...container.querySelectorAll("summary")],
    links: [...container.querySelectorAll("a[href]")].filter(
      (link): link is HTMLAnchorElement => link instanceof HTMLAnchorElement,
    ),
    tabOrder: controls
      .filter((control) => control.tagName === "SUMMARY" || control.closest("details:not([open])") === null)
      .map((control) => [control.tagName, control.textContent]),
  };
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  await i18n.changeLanguage("en");
  return found;
}

// Spec: Sol on P2-3 (S2) and the orchestrator, 16:34, for b89: the source link sits beside the fold's heading, not
// inside its summary, which is the fold's toggle: a link inside it is a control inside a control. The toggle is named
// by its input and result alone; Tab goes from an input's toggle to its source link, then to the next input.
it.each([
  ["de", "Prüfung der Annotationen Bestanden", "aus Eintrag 10", "aus Eintrag 84"],
  ["en", "Check of the annotations Pass", "from entry 10", "from entry 84"],
])(
  "names an input's source entry in words, as a link beside its fold's toggle (%s)",
  async (language, checkName, fromCheck, fromNotes) => {
    const { summaries, links, tabOrder } = await rendered(
      language,
      request({ status: "pass", results: [checkResult("pass", 0)] }),
    );
    // Neither the toggle nor the link takes a name from an attribute, so each is named by its content (accname 1.2).
    expect(
      [...summaries, ...links].filter(
        (control) => control.hasAttribute("aria-label") || control.hasAttribute("aria-labelledby"),
      ),
    ).toEqual([]);
    expect(summaries.map((summary) => summary.textContent)).toEqual([checkName, "Notes"]);
    expect(summaries.map((summary) => summary.querySelector("a"))).toEqual([null, null]);
    expect(tabOrder).toEqual([
      ["SUMMARY", checkName],
      ["A", fromCheck],
      ["SUMMARY", "Notes"],
      ["A", fromNotes],
    ]);
    expect(
      links.map((link) => [link.textContent, link.getAttribute("href"), link.classList.contains("app-link-cue-up")]),
    ).toEqual([
      [fromCheck, appPaths.thread("fictional-thread", 10), true],
      [fromNotes, appPaths.thread("fictional-thread", 84), true],
    ]);
  },
);

// The verdict always shows, and the findings beside it: a passing check may hold warnings (Sol r1 S1).
it.each([
  [
    "de",
    { status: "fail", results: [checkResult("fail", 2), checkResult("pass", 0)] },
    ["Fehlgeschlagen", "2 Befunde"],
  ],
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

// Spec: the orchestrator, 14 Dec (walk of "Improve the ontology"): a review step whose Workflow wires no annotations
// showed empty folds ("Annotation check, Annotations, Question flags"); a fold that has nothing to show is not drawn.
it("draws no fold for an input that has nothing to show", async () => {
  const payload = request({ status: "pass", results: [checkResult("pass", 0)] });
  const unwired = {
    slot: "question_flags",
    from_entry: null,
    part: null,
    text: "",
    value: null,
    label: "Question flags",
  };
  const summaries = await headings("en", { ...payload, inputs: [...payload.inputs, unwired] });
  expect(summaries.map((summary) => summary.textContent)).toEqual(["Check of the annotations Pass", "Notes"]);
});

// The walk after that fix: a past review request whose other inputs were empty opened its one change set in the log.
it("keeps an input folded that dropping the empty ones left alone", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const payload = request({ status: "pass", results: [checkResult("pass", 0)] });
  const [, notes] = payload.inputs;
  const unwired = {
    slot: "question_flags",
    from_entry: null,
    part: null,
    text: "",
    value: null,
    label: "Question flags",
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(
          SourceDocumentContext.Provider,
          { value: READ_THROUGH },
          createElement(
            ThreadContext.Provider,
            { value: CONTEXT },
            createElement(HumanStepInputs, {
              payload: { ...payload, inputs: notes === undefined ? [] : [notes, unwired] },
            }),
          ),
        ),
      ),
    );
    await Promise.resolve();
  });
  expect([...container.querySelectorAll("details")].map((fold) => fold.open)).toEqual([false]);
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
});
