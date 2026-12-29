import { beforeEach, expect, it, vi } from "vitest";
import { requestJson } from "../../../api/http/httpClient";
import { readThread } from "../../../api/threads/threadsApi";
import { UiErrorException } from "../../../errors/uiError";
import { listSourceConnections } from "./sourceConnectionsApi";

/** The connections page loads when an update's Run is gone (its request is withdrawn at the next sweep). Fictional data only. */

vi.mock("../../../api/http/httpClient", async (original) => ({ ...(await original<object>()), requestJson: vi.fn() }));
vi.mock("../../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));
vi.mock("../../../api/access/accessApi", () => ({ listProjectPeople: vi.fn().mockResolvedValue([]) }));

const connection = {
  connection_id: "connection",
  corpus_id: "corpus",
  branch: "main",
  host: "fictional-host",
  policy: "automatic",
  upstream: "B",
  upstream_at: null,
  imported: "A",
  imported_at: null,
  imported_selection: null,
  available: null,
  requests: [{ new_commit: "B", old_commit: "A", state: "started", thread: "removed-run", failure: null }],
  state: "update_running",
  fetch_failure: null,
};

beforeEach(() => {
  vi.mocked(requestJson).mockImplementation(({ path, decodeResponse }) =>
    Promise.resolve(
      decodeResponse(
        path.endsWith("/sources")
          ? [{ repository_id: "source", name: "Fictional source", upstream_remote: null }]
          : [connection],
      ),
    ),
  );
});

// A Run whose start is still being written is not found yet either: that is no word on whether the person reads it.
it.each([
  ["was removed", {}, "unavailable"],
  ["is still being started", { starting: true }, "failed"],
])("shows a connection whose current update Run %s instead of failing the page", async (_case, marked, check) => {
  vi.mocked(readThread).mockRejectedValue(
    new UiErrorException({
      kind: "problem",
      problem: {
        type: "urn:dmw:error:resource_not_found",
        title: "",
        status: 404,
        detail: "",
        instance: "/",
        code: "resource_not_found",
        requestId: "",
        details: { resource_kind: "thread", ...marked },
      },
    }),
  );
  const [view] = await listSourceConnections("project", new AbortController().signal);
  expect(view?.connection.connectionId).toBe("connection");
  expect([view?.thread, view?.runCheck]).toEqual([null, check]);
});

// Spec: a connection keeps its recorded state; that its Run gave no answer is told apart from a Run one can't open.
it("keeps the connection where its Run gives no answer, and says that none came", async () => {
  vi.mocked(readThread).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  const [view] = await listSourceConnections("project", new AbortController().signal);
  expect(view?.connection.state).toBe("update_running");
  expect([view?.thread, view?.runCheck]).toEqual([null, "failed"]);
});

it("takes a read called off for no answer about the Run", async () => {
  vi.mocked(readThread).mockRejectedValue(new DOMException("left", "AbortError"));
  await expect(listSourceConnections("project", new AbortController().signal)).rejects.toThrow("left");
});

// Spec: an import's receipt acts on the first word on its own Run: another source's failure must not take it away.
it("reads one source's connections alone, whatever another source answers", async () => {
  vi.mocked(readThread).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  vi.mocked(requestJson).mockImplementation(({ path, decodeResponse }) => {
    if (path.includes("/another/")) return Promise.reject(new UiErrorException({ kind: "serverUnreachable" }));
    const sources = ["another", "source"].map((id) => ({ repository_id: id, name: id, upstream_remote: null }));
    return Promise.resolve(decodeResponse(path.endsWith("/sources") ? sources : [connection]));
  });
  const { signal } = new AbortController();
  expect(await listSourceConnections("project", signal, "source")).toMatchObject([{ runCheck: "failed" }]);
  await expect(listSourceConnections("project", signal)).rejects.toBeInstanceOf(UiErrorException);
});
