// @vitest-environment happy-dom
import i18n from "i18next";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { refused } from "../api/access/decisionFixtures";
import { reportRefusedRequest } from "../api/http/refusedRequests";
import { listProjects, readProject } from "../api/projectsApi";
import { useProjectList, useProjects } from "./projectContext";
import ProjectProvider from "./ProjectProvider";
import ProjectScopeProvider from "./ProjectScopeProvider";
import { CHRONICLE, ChronicleServer, settle, WORKSHOP } from "./windowReachServer";

/**
 * Spec: web-app.md WA-15: after a refused answer to any request the window asks the server for its projects again. A
 * project the list then lacks is named nowhere; one it still lists stays as it is, with what the person was typing.
 * The refusal itself closes nothing. The real providers over the server double. Fictional data.
 */

vi.mock("../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../session/sessionContext", () => ({ useSession: () => ({ session: null }) }));
vi.mock("../session/sessionMachine", () => ({ sessionDecision: () => refused() }));

let server: ChronicleServer;
let root: Root;
let host: HTMLDivElement;

/** A page of the project, with a text field that keeps what is typed only as long as the page stays. */
function Page() {
  const { selectedProject } = useProjects();
  const name = selectedProject?.status === "loaded" ? selectedProject.value.project.name : "…";
  return createElement("label", null, name, createElement("input", { defaultValue: "" }));
}
/** The names a chooser or a dialog outside every project offers. */
function Names() {
  const { projects } = useProjectList();
  return createElement(
    "ul",
    null,
    projects.status === "loaded" ? projects.value.map(({ name }) => name).join(",") : projects.status,
  );
}

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  server = new ChronicleServer();
  server.set(true);
  vi.mocked(listProjects).mockImplementation(server.listProjects);
  vi.mocked(readProject).mockImplementation(server.readProject);
  host = document.createElement("div");
  root = createRoot(host);
  act(() => {
    root.render(
      createElement(ProjectProvider, {
        workedIn: null,
        children: [
          createElement(Names, { key: "names" }),
          createElement(ProjectScopeProvider, {
            key: "tab",
            projectId: CHRONICLE.projectId,
            outOfReach: () => createElement("p", null, "out of reach"),
            children: createElement(Page),
          }),
        ],
      }),
    );
  });
  await settle();
  await answerAll();
  const field = host.querySelector("input");
  if (field !== null) field.value = "typed, not saved";
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

async function answerAll() {
  for (let index = server.pending()[0]; index !== undefined; index = server.pending()[0]) await server.arrive(index);
}
/** The server refuses some request of the window, as `send` tells it. */
async function refusal(status = 403) {
  act(() => {
    reportRefusedRequest({
      error: { kind: "unexpectedResponse", status, reason: "notProblemDetails" },
      decidesReach: null,
    });
  });
  await settle();
}
async function pass(seconds: number) {
  await act(() => vi.advanceTimersByTimeAsync(seconds * 1000));
  await settle();
}
const names = () => host.querySelector("ul")?.textContent;
const typed = () => host.querySelector("input")?.value;
const lists = () => server.sent.filter(({ kind }) => kind === "list").length;

it("lets go of a project everywhere once the list, asked after a refusal, lacks it", async () => {
  server.set(false);
  await refusal();
  // Told, but not yet confirmed: the refusal alone changes nothing.
  expect(host.textContent).toContain(CHRONICLE.name);
  await answerAll();
  expect(host.textContent).not.toContain(CHRONICLE.name);
  expect(host.textContent).toContain("out of reach");
  expect(names()).toBe(WORKSHOP.name);
});

it("costs a person still in the project a list read, and nothing they typed", async () => {
  const before = server.sent.length;
  for (const status of [401, 403, 403]) await refusal(status);
  await answerAll();
  await pass(15);
  await answerAll();
  await pass(60);
  expect(typed()).toBe("typed, not saved");
  expect(host.textContent).toContain(CHRONICLE.name);
  expect(server.sent.slice(before).map(({ kind }) => kind)).toEqual(["list", "list"]);
});

it("keeps every page and name while the server gives no answer, then lets go of each project lost", async () => {
  server.workshopListed = false;
  server.unreachable = true;
  await refusal();
  expect(typed()).toBe("typed, not saved");
  expect(names()).toBe(`${WORKSHOP.name},${CHRONICLE.name}`);
  // The second project is lost while the question about the first is still out, which then fails.
  server.set(false);
  await refusal();
  await answerAll();
  expect(names()).toBe(`${WORKSHOP.name},${CHRONICLE.name}`);
  await pass(30);
  await answerAll();
  expect(names()).toBe("");
  expect(host.textContent).not.toContain(CHRONICLE.name);
});

it("asks no more once a list read for another reason has answered", async () => {
  server.unreachable = true;
  await refusal();
  await answerAll();
  server.set(false);
  act(() => {
    i18n.emit("languageChanged", "de");
  });
  await settle();
  await answerAll();
  expect(host.textContent).not.toContain(CHRONICLE.name);
  const before = lists();
  await pass(120);
  expect(lists()).toBe(before);
});

it("is not answered by a list sent before the refusal", async () => {
  act(() => {
    i18n.emit("languageChanged", "de");
  });
  await settle();
  const early = server.pending();
  server.set(false);
  await refusal();
  const asked = server.pending().filter((index) => !early.includes(index));
  expect(asked).toHaveLength(1);
  for (const index of early) await server.arrive(index);
  expect(host.textContent).toContain(CHRONICLE.name);
  await answerAll();
  expect(host.textContent).not.toContain(CHRONICLE.name);
});

it("does not believe a list that answers after its 15 s", async () => {
  server.deaf = true;
  server.set(false);
  await refusal();
  const [late = -1] = server.pending();
  server.set(true);
  await pass(15);
  await server.arrive(late);
  expect(typed()).toBe("typed, not saved");
  const before = lists();
  await pass(15);
  expect(lists()).toBe(before + 1);
});
