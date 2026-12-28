// @vitest-environment happy-dom
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listProjects, readProject } from "../projectsApi";
import { requestJson } from "./httpClient";
import { LIVE_ACCESS_LOST, listenForRefusedRequests, type RefusedRequest } from "./refusedRequests";
import { rememberSession } from "./sessionCredentials";

/**
 * Spec: web-app.md WA-15: the window is told of every refused answer to a signed-in session's request, whatever its
 * caller does with it. The real HTTP client; `fetch` is a double. Fictional data.
 */

vi.mock("../../serverStatus/appBuild", async (original) => ({
  ...(await original<object>()),
  servedBuildIsNewer: () => Promise.resolve(false),
}));

const SESSION = { csrfToken: "fictional", sessionTag: "fictional-tag" };
const problem = (status: number, code: string, details: object = {}) =>
  new Response(JSON.stringify({ status, code, details }), {
    status,
    headers: { "content-type": "application/problem+json" },
  });

let told: RefusedRequest[];
let stop: () => void;
let answers: Record<string, () => Promise<Response>>;
beforeEach(() => {
  told = [];
  stop = listenForRefusedRequests((refused) => refused !== LIVE_ACCESS_LOST && told.push(refused));
  answers = {};
  rememberSession(SESSION);
  vi.stubGlobal("fetch", (url: string) => {
    const path = Object.keys(answers).find((end) => url.endsWith(end));
    return path === undefined ? Promise.reject(new TypeError("no answer")) : answers[path]?.();
  });
});
afterEach(() => {
  stop();
  rememberSession(null);
  vi.unstubAllGlobals();
});

const read = (path: `/${string}`, signal?: AbortSignal) =>
  requestJson({ method: "GET", path, decodeResponse: (body) => body, ...(signal === undefined ? {} : { signal }) });
const codes = () => told.map(({ error }) => (error.kind === "problem" ? error.problem.code : error.kind));

it("tells of a refusal its caller drops", async () => {
  answers["/givers"] = () => Promise.resolve(problem(404, "resource_not_found", { resource_kind: "project" }));
  await read("/givers").catch(() => null);
  expect(codes()).toEqual(["resource_not_found"]);
});

it("tells of a refusal that arrives after another reading of the same join failed", async () => {
  let refuse: (answer: Response) => void = () => undefined;
  answers["/item"] = () => Promise.resolve(new Response("", { status: 502 }));
  answers["/viewer"] = () =>
    new Promise((resolve) => {
      refuse = resolve;
    });
  const viewer = read("/viewer");
  await expect(Promise.all([read("/item"), viewer])).rejects.toThrow();
  refuse(problem(403, "permission_denied"));
  await viewer.catch(() => undefined);
  expect(codes()).toEqual(["serverUnreachable", "permission_denied"]);
});

it("tells before the caller learns of it", async () => {
  answers["/item"] = () => Promise.resolve(new Response("", { status: 403 }));
  const toldBefore = await read("/item").catch(() => told.length);
  expect(toldBefore).toBe(1);
});

it("says of the project list and an overview what they are", async () => {
  answers["/projects"] = () => Promise.resolve(new Response("", { status: 403 }));
  answers["/projects/fictional"] = () => Promise.resolve(problem(403, "permission_denied"));
  answers["/item"] = () => Promise.resolve(new Response("", { status: 403 }));
  await listProjects().catch(() => undefined);
  await readProject("fictional").catch(() => undefined);
  await read("/item").catch(() => undefined);
  expect(told.map(({ decidesReach }) => decidesReach)).toEqual(["projectList", "projectOverview", null]);
});

it("tells nothing of a stopped request, one sent signed out, or a session that has ended", async () => {
  const stopped = new AbortController();
  answers["/stopped"] = () => {
    stopped.abort();
    return Promise.reject(new DOMException("The read was stopped.", "AbortError"));
  };
  await read("/stopped", stopped.signal).catch(() => undefined);
  answers["/ended"] = () => {
    rememberSession(null);
    return Promise.resolve(new Response("", { status: 401 }));
  };
  await read("/ended").catch(() => undefined);
  answers["/signed-out"] = () => Promise.resolve(new Response("", { status: 401 }));
  await read("/signed-out").catch(() => undefined);
  expect(told).toEqual([]);
});
