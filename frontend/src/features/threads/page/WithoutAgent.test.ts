import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";
import type { OpenTurnView } from "./threadPageContext";
import WithoutAgent from "./WithoutAgent";

const context = vi.hoisted(() => ({
  viewerIsHost: true,
  openTurn: null as OpenTurnView | null,
  viewer: { actions: [] as unknown[] },
}));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("./threadPageContext", () => ({
  useThreadContext: () => ({
    ...context,
    overview: { host: "owner", viewer: context.viewer },
    nameOf: (id: string) => id,
  }),
}));
// The open turn's state, progress and Cancel are TurnControls' own; here only whether the panel keeps them.
vi.mock("../composer/TurnControls", () => ({ default: () => "turn-controls" }));

const RELEASE_RUNNING: OpenTurnView = {
  turnId: "release-turn",
  executor: "tool",
  runsOnServer: true,
  state: "dispatched",
  stepKey: "release",
  requestedAt: "2026-11-16T22:00:00Z",
  displayState: "running",
  waitingForSlotSince: null,
};

function panel(viewer: {
  host: boolean;
  mayFork: boolean;
  turn: OpenTurnView | null;
  held?: boolean;
  latest?: Record<string, unknown>;
}): string {
  context.viewerIsHost = viewer.host;
  context.openTurn = viewer.turn;
  const answering =
    viewer.held === true ? [{ action: "answer_request", target: "7", refusal: "host_lacks_permission" }] : [];
  context.viewer = {
    actions: [
      ...answering,
      ...(viewer.latest === undefined ? [] : [{ action: "fork_at_latest", target: null, ...viewer.latest }]),
    ],
  };
  return renderToStaticMarkup(
    createElement(WithoutAgent, { mayFork: viewer.mayFork, atEntry: 7, onFork: () => undefined }),
  );
}

// Spec: package run-needs-honest, Sol r1 finding 1. A Run with no agent has no message field (IM-THREAD: "people are
// reached through person steps, with no free chat"), but a tool it runs can still be followed and cancelled, by its
// owner or anyone the server lets cancel it; someone else who may fork it is told what a fork starts with.
it("keeps the open turn's controls for everyone while a tool runs, where no message field is", () => {
  expect(panel({ host: true, mayFork: true, turn: RELEASE_RUNNING })).toContain("turn-controls");
  expect(panel({ host: false, mayFork: false, turn: RELEASE_RUNNING })).toContain("turn-controls");
});

it("offers a fork, saying what it starts with, only to someone else who may fork", () => {
  const reader = panel({ host: false, mayFork: true, turn: null });
  expect(reader).toContain("threads.fork.ownCopy");
  expect(reader).not.toContain("turn-controls");
  expect(panel({ host: true, mayFork: true, turn: RELEASE_RUNNING })).not.toContain("threads.fork.ownCopy");
  expect(panel({ host: false, mayFork: false, turn: null })).toBe("");
});

it("leaves the fork to the waiting step where its host can't answer it", () => {
  // Spec: the orchestrator's walk on 710adf694, fault 1: the step's "Fork and run it yourself" is the one Fork offered.
  expect(panel({ host: false, mayFork: true, turn: null, held: true })).toBe("");
});

it("offers no fork where module C refuses a fork at the latest entry for what the Run's process schema needs", () => {
  // Spec: the orchestrator's walk on d0763d1ea, fault 3: on Bruno's release Run, Konrad's fork card led only to "You
  // need …"; the server says so beforehand (`fork_at_latest`, its source the process schema).
  const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  const lacking = { refusal: "missing_permission", concern: "viewer", remedy, permission_source: "process_schema" };
  expect(panel({ host: false, mayFork: true, turn: null, latest: lacking })).toBe("");
  expect(panel({ host: false, mayFork: true, turn: null, latest: { refusal: null } })).toContain(
    "threads.fork.ownCopy",
  );
});
