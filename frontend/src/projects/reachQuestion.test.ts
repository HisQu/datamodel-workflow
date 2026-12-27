// @vitest-environment happy-dom
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { UiErrorException, type UiError } from "../errors/uiError";
import { asksForReach, ReachQuestion } from "./reachQuestion";

/**
 * Spec: web-app.md WA-15: which refused answers make the window ask the server for its projects again, and when the
 * question goes out: one at a time, at least 15 s apart, 30 s after one that failed, answered only by a list sent
 * after the last refusal. Fictional data.
 */

const problem = (status: number, code: string, details: Record<string, string | object> = {}): UiError => ({
  kind: "problem",
  problem: { type: "", title: "", status, detail: "", instance: "", code, requestId: "", details: { ...details } },
});
const plain = (status: number): UiError => ({ kind: "unexpectedResponse", status, reason: "notProblemDetails" });

const ANSWERS: readonly (readonly [string, UiError, boolean])[] = [
  ["lacking View", problem(403, "permission_denied", { remedy: { needs: "view" } }), true],
  ["lacking another permission", problem(403, "permission_denied", { remedy: { needs: "propose" } }), false],
  ["a refusal that names no permission", problem(403, "permission_denied", { reason: "not_offered" }), true],
  ["a deleted project", problem(404, "resource_not_found", { resource_kind: "project" }), true],
  ["a Run not found", problem(404, "resource_not_found", { resource_kind: "thread" }), true],
  ["a project without content yet", problem(404, "resource_not_found", { resource_kind: "project_content" }), false],
  ["a plain 401", plain(401), true],
  ["a plain 403", plain(403), true],
  ["a plain 404", plain(404), false],
  ["an ended session", problem(401, "authentication_required"), false],
  ["a value to correct", problem(422, "invalid_value"), false],
  ["the server's own fault", problem(500, "internal_error"), false],
  ["no answer", { kind: "serverUnreachable" }, false],
];

it.each(ANSWERS)("asks, or not, after %s", (_name, error, asks) => {
  expect(asksForReach({ error, decidesReach: null })).toBe(asks);
  // A refused list would ask for itself without end.
  expect(asksForReach({ error, decidesReach: "projectList" })).toBe(false);
  // The server's refusal of an overview is a verdict; a plain one is none.
  expect(asksForReach({ error, decidesReach: "projectOverview" })).toBe(asks && error.kind !== "problem");
});

/** The question over a window whose reads are numbered as they are sent. */
let sent: number;
let lists: { readonly number: number; answer: () => void; fail: () => void; readonly signal: AbortSignal }[];
let question: ReachQuestion;
let stop: () => void;
const readList = (signal: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    const number = (sent += 1);
    lists.push({
      number,
      signal,
      answer: () => {
        question.listAnswered(number);
        resolve();
      },
      fail: () => {
        reject(new UiErrorException({ kind: "serverUnreachable" }));
      },
    });
  });
const refuse = () => {
  question.refused(sent);
};
const pass = (seconds: number) => vi.advanceTimersByTimeAsync(seconds * 1000);
const list = (index: number) => {
  const found = lists[index];
  if (found === undefined) throw new Error(`No list ${String(index)} was sent.`);
  return found;
};
function show(hidden: boolean) {
  vi.spyOn(document, "hidden", "get").mockReturnValue(hidden);
  document.dispatchEvent(new Event("visibilitychange"));
}

beforeEach(() => {
  vi.useFakeTimers();
  sent = 0;
  lists = [];
  question = new ReachQuestion();
  stop = question.start(readList);
});
afterEach(() => {
  stop();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

it("asks at once after a quiet time, and falls quiet once answered", async () => {
  refuse();
  expect(lists).toHaveLength(1);
  list(0).answer();
  await pass(120);
  expect(lists).toHaveLength(1);
});

it("puts one question for many refusals, and one more for those that arrived while it was out", async () => {
  for (let pane = 0; pane < 10; pane += 1) refuse();
  expect(lists).toHaveLength(1);
  list(0).answer();
  await pass(14);
  expect(lists).toHaveLength(1);
  await pass(1);
  expect(lists).toHaveLength(2);
  list(1).answer();
  await pass(120);
  expect(lists).toHaveLength(2);
});

it("asks at most four times a minute for a page refused every three seconds", async () => {
  for (let second = 0; second < 60; second += 3) {
    if (second > 0) await pass(3);
    refuse();
    lists.at(-1)?.answer();
  }
  expect(lists).toHaveLength(4);
});

it("keeps a question that failed open, a refusal meanwhile included, and puts it again after 30 s", async () => {
  refuse();
  refuse();
  list(0).fail();
  await pass(29);
  expect(lists).toHaveLength(1);
  await pass(1);
  expect(lists).toHaveLength(2);
  list(1).answer();
  await pass(120);
  expect(lists).toHaveLength(2);
});

it("gives a list 15 s, then asks again", async () => {
  refuse();
  await pass(15);
  expect(list(0).signal.aborted).toBe(true);
  await pass(15);
  expect(lists).toHaveLength(2);
});

it.each(["focus", "online"])("asks again sooner on %s, yet never within 15 s", async (event) => {
  refuse();
  list(0).fail();
  await pass(5);
  window.dispatchEvent(new Event(event));
  await pass(9);
  expect(lists).toHaveLength(1);
  await pass(1);
  expect(lists).toHaveLength(2);
});

it("waits while the window is hidden", async () => {
  show(true);
  refuse();
  await pass(60);
  expect(lists).toHaveLength(0);
  show(false);
  expect(lists).toHaveLength(1);
});

it("is answered by any list sent after the refusal, and by none sent before it", async () => {
  sent = 1; // A list the window sent for a new language, still on its way.
  refuse();
  question.listAnswered(1);
  list(0).fail();
  await pass(30);
  expect(lists).toHaveLength(2);
  refuse();
  question.listAnswered((sent += 1)); // Another list, sent after that refusal, answers first.
  // The question's own is stopped, so it never runs beside the next one.
  expect(list(1).signal.aborted).toBe(true);
  list(1).fail();
  await pass(120);
  expect(lists).toHaveLength(2);
});

it("keeps its question and its pace when the window's effects start again", async () => {
  refuse();
  stop();
  expect(list(0).signal.aborted).toBe(true);
  stop = question.start(readList);
  expect(lists).toHaveLength(1);
  await pass(15);
  expect(lists).toHaveLength(2);
});
