// @vitest-environment happy-dom
import { beforeEach, describe, expect, it, vi } from "vitest";
import { getExtraction } from "../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../api/knowledgeData/knowledgeDataDecoders";
import type { IncomingHostOffer, ThreadOverview } from "../../api/threads/threadDecoders";
import { listIncomingHostOffers } from "../../api/threads/threadHostingApi";
import { readThread } from "../../api/threads/threadsApi";
import { toUiError, UiErrorException } from "../../errors/uiError";
import { askThingProjects, newThingProjectsCache, projectForPlace, sectionProjects } from "./thingProjects";

vi.mock("../../api/knowledgeData/knowledgeDataApi", async (original) => ({
  ...(await original<object>()),
  getExtraction: vi.fn(),
}));
vi.mock("../../api/threads/threadHostingApi", async (original) => ({
  ...(await original<object>()),
  listIncomingHostOffers: vi.fn(),
}));
vi.mock("../../api/threads/threadsApi", async (original) => ({ ...(await original<object>()), readThread: vi.fn() }));

const READABLE = ["project-a", "project-b"];
const held = (...projects: string[]) => ({ kind: "held", projects }) as const;

// Spec: Q-37 and the orchestrator's decisions of 19 Nov: a thing opens in its own project; a section in the default
// project (the last worked in, else the only one, else the chooser); never a guess between two projects; a thing
// that can't be read says so, never "no project".
describe("where a place opens (Q-37)", () => {
  it("opens a thing in its own project, whichever project the tab or the person was in", () => {
    expect(projectForPlace(held("project-b"), "project-a", null, READABLE)).toEqual({
      kind: "open",
      projectId: "project-b",
    });
    expect(projectForPlace(held("project-a"), null, "project-a", READABLE)).toEqual({
      kind: "open",
      projectId: "project-a",
    });
  });

  it("opens a section in the project last worked in, else the only one, else lets the person choose", () => {
    expect(projectForPlace(null, null, "project-b", READABLE)).toEqual({ kind: "open", projectId: "project-b" });
    expect(projectForPlace(null, null, null, ["project-a"])).toEqual({ kind: "open", projectId: "project-a" });
    expect(projectForPlace(null, null, null, READABLE)).toEqual({ kind: "choose", choices: READABLE });
    // A project last worked in that the person can't open any more is no answer.
    expect(projectForPlace(null, null, "project-gone", READABLE)).toEqual({ kind: "choose", choices: READABLE });
  });

  it("never guesses between two projects that hold a thing, and keeps the preferred one among them", () => {
    expect(projectForPlace(held(...READABLE), null, null, READABLE)).toEqual({ kind: "choose", choices: READABLE });
    expect(projectForPlace(held(...READABLE), null, "project-b", READABLE)).toEqual({
      kind: "open",
      projectId: "project-b",
    });
  });

  it("says a thing is in a project the person can't open, and never opens it in the project last worked in", () => {
    expect(projectForPlace({ kind: "refused" }, null, "project-a", READABLE)).toEqual({ kind: "refused" });
  });
});

// Spec: IM-PROJECTS (24 Nov): DMW's own project stays open for reading, but is never where work opens on its own
// while the person can open another project.
it("opens a section in DMW's own project only when it is the one project the person can open", () => {
  const core = { projectId: "dmw", name: "DMW", installationOwned: true, basis: null };
  const workshop = { projectId: "project-a", name: "Fictional workshop", installationOwned: false, basis: null };
  expect(projectForPlace(null, null, "dmw", sectionProjects([core, workshop]))).toEqual({
    kind: "open",
    projectId: "project-a",
  });
  expect(projectForPlace(null, null, null, sectionProjects([core]))).toEqual({ kind: "open", projectId: "dmw" });
});

// Spec: curation-ui.md, a result has one address, which everyone who may read the result opens; "See others' Runs"
// (accounts.md GS-2) is asked for the Run, never for its result.
describe("a result's project", () => {
  const ask = (id: string) =>
    askThingProjects(newThingProjectsCache(), { kind: "result", id }, null, READABLE, new AbortController().signal);
  const notFound = (resource_kind: string) => {
    const problem = { code: "resource_not_found", status: 404, title: "", detail: "", type: "", instance: "/" };
    return new UiErrorException({
      kind: "problem",
      problem: { ...problem, requestId: "", details: { resource_kind } },
    });
  };
  beforeEach(() => {
    vi.mocked(readThread).mockReset().mockRejectedValue(notFound("thread"));
    vi.mocked(getExtraction).mockReset();
  });

  it.each(["run-1#4", "run-1#4/r2"])("is what the read of %s names, also where its Run can't be read", async (key) => {
    vi.mocked(getExtraction).mockResolvedValue({ projectId: "project-b" } as Extraction);
    expect(await ask(key)).toEqual({ kind: "held", projects: ["project-b"] });
    expect(vi.mocked(getExtraction).mock.calls.map(([source]) => source)).toEqual([key]);
    expect(readThread).not.toHaveBeenCalled();
  });

  it("stays unknown to someone outside its project, as the result's own read says", async () => {
    vi.mocked(getExtraction).mockRejectedValue(notFound("extraction"));
    const refused: unknown = await ask("run-1#4").catch((caught: unknown) => caught);
    expect(toUiError(refused)).toMatchObject({ problem: { details: { resource_kind: "extraction" } } });
  });

  it("calls an address that names no result invalid, reading nothing", async () => {
    const refused: unknown = await ask("run-1#four").catch((caught: unknown) => caught);
    expect(toUiError(refused)).toEqual({ kind: "invalidAddress", address: "run-1#four" });
    expect(getExtraction).not.toHaveBeenCalled();
  });
});

// Spec: Q-60, the link a host sends opens for the person the offer was made to, also where they can't open its Run.
describe("a host offer's project", () => {
  const cache = newThingProjectsCache();
  const ask = (id: string) =>
    askThingProjects(cache, { kind: "hostOffer", id }, null, READABLE, new AbortController().signal);
  const waiting = { threadId: "run-1", offerId: "offer-1", projectId: "project-b" } as IncomingHostOffer;
  beforeEach(() => {
    vi.mocked(readThread)
      .mockReset()
      .mockResolvedValue({ projectId: "project-a" } as ThreadOverview);
    vi.mocked(listIncomingHostOffers).mockReset().mockResolvedValue([waiting]);
  });

  it("asks again after a failed look-up, then is what the waiting offer names, its Run unread", async () => {
    vi.mocked(listIncomingHostOffers).mockRejectedValueOnce(new Error("offline"));
    await expect(ask("run-1/offer-1")).rejects.toThrow("offline");
    expect(await ask("run-1/offer-1")).toEqual({ kind: "held", projects: ["project-b"] });
    expect(readThread).not.toHaveBeenCalled();
  });

  it.each(["run-1/offer-2", "run-2/offer-1"])("is its Run's for %s, which is not waiting", async (id) => {
    expect(await ask(id)).toEqual({ kind: "held", projects: ["project-a"] });
    expect(vi.mocked(readThread).mock.calls.map(([threadId]) => threadId)).toEqual([id.split("/")[0]]);
  });
});
