// @vitest-environment happy-dom
import { createElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import ThreadHeader from "./ThreadHeader";
import { ThreadContext, type ThreadContextValue } from "./threadPageContext";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../shell/workspace", () => ({
  useTabTitle: () => undefined,
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
}));
vi.mock("../../../api/threads/threadsApi", () => ({ listForks: () => new Promise(() => undefined) }));
vi.mock("../status/ThreadStatusBadge", () => ({
  default: ({ blocked, completedInFork }: { blocked: string | null; completedInFork: boolean }) =>
    `badge blocked: ${blocked ?? "no"}${completedInFork ? ", completed in a fork" : ""}`,
}));
vi.mock("../runGraph/RunGraphButton", () => ({ default: () => null }));
vi.mock("./ForkLink", () => ({ default: () => "fork-link" }));
// Where the Run runs, with the host role's controls, and what it runs with are their own views; here only whether the
// header shows them. The hosting line leaves out where it runs on a Run that needs no connector (ThreadHeaderHosting.test.ts).
vi.mock("../hosting/HostingLine", () => ({ default: () => "where-it-runs" }));
vi.mock("../hosting/HostOfferPanel", () => ({ ShownHostOffer: () => "offer-to-you" }));
vi.mock("../llmChoice/RunsWithCard", () => ({ ThreadDefaultRunsWith: () => "runs-with" }));

function header(
  needs: ThreadOverview["needs"],
  viewer: { actions: unknown[] } = { actions: [] },
  viewerIsHost = true,
  forks: unknown[] | null = null,
): string {
  const overview = {
    title: "Release the knowledge data",
    state: "saved",
    host: "owner",
    workflow: forks === null ? null : "release-workflow@0003",
    parent: null,
    importedExample: null,
    bindings: { subject: null },
    projection: { open_human_step: viewer.actions.length === 0 ? null : { request_entry: 2, audience: "host" } },
    viewer,
    needs,
  } as unknown as ThreadOverview;
  const context = {
    threadId: "thread-1",
    overview,
    viewerIsHost,
    nameOf: (id: string) => id,
    workflowName: null,
    forks,
  } as unknown as ThreadContextValue;
  return renderToStaticMarkup(
    createElement(
      ThreadContext.Provider,
      { value: context },
      createElement(ThreadHeader, { status: "input", lastEntryNumber: 2, actions: null }),
    ),
  );
}

// Spec: package run-needs-honest (16 Nov), from module C's `needs`: a Run whose process schema has only person steps
// and server tool steps shows no connector state and no LLM choice; IM-THREAD: "without an agent, a connect button,
// not a message" stays for a Run that has an agent.
it("shows its LLM only for a Run that needs one, and its hosting line on every Run", () => {
  // The orchestrator, 17 Nov 23:15: the host role's controls are the hosting line's, on every Run.
  const personAndServerSteps = header({ connector: false, llm: false });
  expect(personAndServerSteps).toContain("where-it-runs");
  expect(personAndServerSteps).not.toContain("runs-with");

  const withAgent = header({ connector: true, llm: true });
  expect(withAgent).toContain("where-it-runs");
  expect(withAgent).toContain("runs-with");

  const connectorTool = header({ connector: true, llm: false });
  expect(connectorTool).toContain("where-it-runs");
  expect(connectorTool).not.toContain("runs-with");
});

it("shows an offer of the host role to the viewer on a Run that needs no DMW Connector too", () => {
  // Spec: the orchestrator's walk 4 on 07cdaf562 (o-en-02, o-en-03, o-de-01): Bruno offered his release Run's host role
  // to Konrad, whose link opened the bare Run: the card lived in the hosting line, which such a Run doesn't show.
  expect(header({ connector: false, llm: false })).toContain("offer-to-you");
  expect(header({ connector: true, llm: true })).toContain("offer-to-you");
});

it("shows its badge blocked where the waiting step can't be answered, as the step says it to this viewer", () => {
  // Spec: the orchestrator's walk on 710adf694, faults 1 and 2: on held-release Bruno's badge read "Waiting for Konrad"
  // while the step said nobody can answer there, and Konrad's read Input as if he could answer.
  const releasing = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  const answering = (refusal: string) => ({
    actions: [{ action: "answer_request", target: "2", refusal, concern: "viewer", remedy: releasing }],
  });
  const needs = { connector: false, llm: false };
  expect(header(needs, answering("host_lacks_permission"), false)).toContain("badge blocked: threads.waits.hostLacks");
  expect(header(needs, answering("missing_permission"), true)).toContain("badge blocked: refusals.blocked.need");
  expect(header(needs, answering("saved_not_host"), false)).toContain("badge blocked: no");
  expect(header(needs)).toContain("badge blocked: no");
});

it("shows a held Run's badge completed in a fork, not blocked, to its host and a releaser", () => {
  // Spec: walk 5 on 09cfe156d, h1: after Bruno's fork released, Konrad's held Run still read "Blocked"; the completed
  // fork leads its step. Sol on a7efba949: Input or "Waiting for" its host isn't true either; the badge says so.
  const releasing = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  const answering = (refusal: string) => ({
    actions: [{ action: "answer_request", target: "2", refusal, concern: "viewer", remedy: releasing }],
  });
  const released = [
    {
      threadId: "fork-done",
      projection: { workflow: { reference: "release-workflow@0003", completed: true, active: false } },
    },
  ];
  const needs = { connector: false, llm: false };
  const reading = {
    actions: [
      {
        action: "answer_request",
        target: "2",
        refusal: "missing_permission",
        concern: "viewer",
        permission_source: "action",
        remedy: null,
      },
    ],
  };
  // Module C says the host's own lack is of what the process schema needs.
  const hostLacking = {
    actions: [{ ...answering("missing_permission").actions[0], permission_source: "process_schema" }],
  };
  expect(header(needs, hostLacking, true, released)).toContain("badge blocked: no, completed in a fork");
  expect(header(needs, answering("host_lacks_permission"), false, released)).toContain(
    "badge blocked: no, completed in a fork",
  );
  expect(header(needs, reading, false, released)).not.toContain("completed in a fork");
  expect(header(needs, answering("missing_permission"), true, [])).toContain("badge blocked: refusals.blocked.need");
  expect(header(needs, answering("host_lacks_permission"), false, [])).not.toContain("completed in a fork");
});

it("keeps the badge of a step its viewer may answer though a fork completed the process schema", () => {
  // Spec: Sol on e0eb24fe2, P2 2: "Completed in a fork" shows only where the step is held, as the step says; an
  // ordinary waiting step still needs its answer, so its badge stays Input or "Waiting for" its host.
  const released = [
    {
      threadId: "fork-done",
      projection: { workflow: { reference: "release-workflow@0003", completed: true, active: false } },
    },
  ];
  const answerable = { actions: [{ action: "answer_request", target: "2", refusal: null }] };
  const needs = { connector: false, llm: false };
  expect(header(needs, answerable, true, released)).toContain("badge blocked: no");
  expect(header(needs, answerable, true, released)).not.toContain("completed in a fork");
  expect(header(needs, answerable, false, released)).not.toContain("completed in a fork");
});
